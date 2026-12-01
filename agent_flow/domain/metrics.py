from dataclasses import dataclass

from agent_flow.domain.agent_run import CodeChanges, Usage
from agent_flow.domain.product_goal import PRODUCT_GOAL
from agent_flow.domain.records import AGENT_PROPOSAL, AGENT_RUN, HUMAN_ANSWER, HUMAN_REVIEW, Record
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, REJECTED
from agent_flow.domain.story_run import Flow

USAGE_FIELDS = ("input_tokens", "output_tokens", "reasoning_tokens", "cache_read_tokens", "cache_write_tokens")


@dataclass(frozen=True)
class DevelopmentMetrics:
    """The metrics of one development of a task, calculated from its records.

    plan_approved and code_approved are None when the development did not reach that review; rework_ratio, when the
    Developer wrote no lines with its tools.
    """

    tokens: Usage
    duration_s: float
    human_clarifications: int
    human_revision_cost: int
    plan_approved: bool | None
    code_approved: bool | None
    rework_ratio: float | None
    files_changed_by_commands: int

    @property
    def total_tokens(self) -> int:
        return sum(self.tokens.values())


@dataclass(frozen=True)
class DevelopmentSummary:
    """The metrics of every finished development; a rate is None while nothing reached its review."""

    developments: int
    plans_reviewed: int
    unapproved_plan_rate: float | None
    code_reviewed: int
    code_acceptance_rate: float | None


@dataclass(frozen=True)
class FlowMetrics:
    """What the Product Owner cost in every finished run of one flow of the stories."""

    runs: int
    tokens: Usage
    duration_s: float
    human_clarifications: int

    @property
    def total_tokens(self) -> int:
        return sum(self.tokens.values())


@dataclass(frozen=True)
class ReviewedStory:
    """How many times the Product Owner refined a story in one run, and the status the story ended the run with."""

    run: str | None
    story: str
    refinements: int
    status: str


@dataclass(frozen=True)
class StoryRefinements:
    """Every version the Product Owner refined of a story: while writing it and in each later request, also rejected."""

    story: str
    refinements: int


@dataclass(frozen=True)
class StoriesMetrics(FlowMetrics):
    """The metrics of a flow that writes new stories.

    Each reviewed story ends approved, rejected or at the refinement limit, so the three rates add up to 1; they are
    None while no story was reviewed.
    """

    stories_reviewed: int
    story_acceptance_rate: float | None
    story_rejection_rate: float | None
    story_limit_rate: float | None


@dataclass(frozen=True)
class GenerateMetrics(StoriesMetrics):
    """The metrics of the project start.

    product_goal_approved is False when the human wrote the goal after the last proposal; both goal values are None
    while no goal was proposed.
    """

    product_goal_iterations: int | None
    product_goal_approved: bool | None


@dataclass(frozen=True)
class RefineMetrics(FlowMetrics):
    """The metrics of the requests to refine a story; each refined version is one the Product Owner proposed.

    average_refinements_to_approve counts the versions of the requests that ended approved; it and the rate are None
    while there are none.
    """

    refined_versions: int
    refinement_acceptance_rate: float | None
    average_refinements_to_approve: float | None


@dataclass(frozen=True)
class BacklogMetrics:
    generate: GenerateMetrics
    add: StoriesMetrics
    refine: RefineMetrics
    stories: list[StoryRefinements]


def development_metrics(records: list[Record]) -> DevelopmentMetrics:
    return DevelopmentMetrics(
        tokens=tokens(records),
        duration_s=duration(records),
        human_clarifications=human_clarifications(records),
        human_revision_cost=rejected_reviews(records, "code"),
        plan_approved=approved(records, "plan"),
        code_approved=approved(records, "code"),
        rework_ratio=rework_ratio(records),
        files_changed_by_commands=sum(changes["files_changed_by_commands"] for changes in code_changes(records)),
    )


def development_summary(developments: list[DevelopmentMetrics]) -> DevelopmentSummary:
    plans = [metrics.plan_approved for metrics in developments if metrics.plan_approved is not None]
    code = [metrics.code_approved for metrics in developments if metrics.code_approved is not None]
    return DevelopmentSummary(
        developments=len(developments),
        plans_reviewed=len(plans),
        unapproved_plan_rate=rate(plans.count(False), len(plans)),
        code_reviewed=len(code),
        code_acceptance_rate=rate(code.count(True), len(code)),
    )


def backlog_metrics(records: list[Record]) -> BacklogMetrics:
    """The metrics of each flow of the stories, from the records of the finished runs tagged with their flow and run."""
    return BacklogMetrics(
        generate=generate_metrics(of_flow(records, Flow.GENERATE)),
        add=stories_metrics(of_flow(records, Flow.ADD)),
        refine=refine_metrics(of_flow(records, Flow.REFINE)),
        stories=refinements_per_story(records),
    )


def flow_metrics(records: list[Record]) -> FlowMetrics:
    return FlowMetrics(
        runs=len({record.get("run") for record in records}),
        tokens=tokens(records),
        duration_s=duration(records),
        human_clarifications=human_clarifications(records),
    )


def stories_metrics(records: list[Record]) -> StoriesMetrics:
    statuses = [story.status for story in reviewed_stories(records)]
    return StoriesMetrics(
        **vars(flow_metrics(records)),
        stories_reviewed=len(statuses),
        story_acceptance_rate=rate(statuses.count(APPROVED), len(statuses)),
        story_rejection_rate=rate(statuses.count(REJECTED), len(statuses)),
        story_limit_rate=rate(statuses.count(NEEDS_HUMAN_VALIDATION), len(statuses)),
    )


def generate_metrics(records: list[Record]) -> GenerateMetrics:
    return GenerateMetrics(
        **vars(stories_metrics(records)),
        product_goal_iterations=len(proposals(records, PRODUCT_GOAL)) or None,
        product_goal_approved=approved(records, PRODUCT_GOAL),
    )


def refine_metrics(records: list[Record]) -> RefineMetrics:
    requests = reviewed_stories(records)
    versions = sum(request.refinements for request in requests)
    approved_requests = [request.refinements for request in requests if request.status == APPROVED]
    return RefineMetrics(
        **vars(flow_metrics(records)),
        refined_versions=versions,
        refinement_acceptance_rate=rate(len(approved_requests), versions),
        average_refinements_to_approve=average(approved_requests),
    )


def reviewed_stories(records: list[Record]) -> list[ReviewedStory]:
    """One entry per story that ended a run; each review without status sent the story back to refine once."""
    refinements, final = {}, {}
    for review in reviews(records, "story"):
        key = review.get("run"), review["story"]
        if review.get("status") is None:
            refinements[key] = refinements.get(key, 0) + 1
        else:
            final[key] = review["status"]
    return [ReviewedStory(*key, refinements.get(key, 0), status) for key, status in final.items()]


def refinements_per_story(records: list[Record]) -> list[StoryRefinements]:
    total = {}
    for reviewed in reviewed_stories(records):
        total[reviewed.story] = total.get(reviewed.story, 0) + reviewed.refinements
    return [StoryRefinements(story, refinements) for story, refinements in total.items()]


def proposals(records: list[Record], step: str) -> list[Record]:
    return [proposal for proposal in of_kind(records, AGENT_PROPOSAL) if proposal["step"] == step]


def of_flow(records: list[Record], flow: Flow) -> list[Record]:
    return [record for record in records if record.get("workflow") == flow]


def tokens(records: list[Record]) -> Usage:
    total = dict.fromkeys(USAGE_FIELDS, 0)
    for run in of_kind(records, AGENT_RUN):
        usage = run.get("usage") or {}
        for field in USAGE_FIELDS:
            total[field] += usage.get(field, 0)
    return total


def duration(records: list[Record]) -> float:
    return round(sum(run["duration_s"] for run in of_kind(records, AGENT_RUN)), 3)


def rework_ratio(records: list[Record]) -> float | None:
    """The share of the lines the Developer wrote that it rewrote or discarded before delivering them."""
    runs = code_changes(records)
    return rate(sum(changes["reworked_lines"] for changes in runs), sum(changes["written_lines"] for changes in runs))


def code_changes(records: list[Record]) -> list[CodeChanges]:
    return [run["changes"] for run in of_kind(records, AGENT_RUN) if run.get("changes")]


def human_clarifications(records: list[Record]) -> int:
    """The questions the agents asked the humans because they lacked information; the reviews do not count."""
    return sum(len(record.get("questions", [])) for record in records if record["kind"] in (AGENT_RUN, HUMAN_ANSWER))


def rejected_reviews(records: list[Record], stage: str) -> int:
    return sum(not review["approved"] for review in reviews(records, stage))


def approved(records: list[Record], stage: str) -> bool | None:
    stage_reviews = reviews(records, stage)
    return any(review["approved"] for review in stage_reviews) if stage_reviews else None


def reviews(records: list[Record], stage: str) -> list[Record]:
    return [review for review in of_kind(records, HUMAN_REVIEW) if review["stage"] == stage]


def of_kind(records: list[Record], kind: str) -> list[Record]:
    return [record for record in records if record["kind"] == kind]


def rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def average(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None
