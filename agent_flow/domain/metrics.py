from dataclasses import dataclass
from datetime import date, datetime, timedelta

from agent_flow.domain.agent_run import CodeChanges, Usage
from agent_flow.domain.product_goal import PRODUCT_GOAL
from agent_flow.domain.records import AGENT_PROPOSAL, AGENT_RUN, HUMAN_ANSWER, HUMAN_REVIEW, Record
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, REJECTED
from agent_flow.domain.story_run import Flow

USAGE_FIELDS = ("input_tokens", "output_tokens", "reasoning_tokens", "cache_read_tokens", "cache_write_tokens")

PRODUCT_OWNER = "product_owner"
DEVELOPER = "developer"
SPRINT_GOAL = "goal"
CANDIDATES = "candidates"
SELECTION = "selection"
TASKS = "tasks"
PUBLISH = "publish"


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


@dataclass(frozen=True)
class AgentCost:
    """The tokens and the time of every run of one agent."""

    tokens: Usage
    duration_s: float

    @property
    def total_tokens(self) -> int:
        return sum(self.tokens.values())


@dataclass(frozen=True)
class StoryEstimate:
    """What the Developer proposed for a story in the first proposal the human reviewed, and what the human approved.

    It holds story points in the estimates and the hours of all the story's tasks in the task hours.
    """

    story: str
    proposed: float
    approved: float

    @property
    def deviation(self) -> float:
        return round(self.approved - self.proposed, 3)


@dataclass(frozen=True)
class StoryTaskReviews:
    """How many proposals of tasks of a story the human reviewed and approved; each one holds all the story's tasks."""

    story: str
    reviewed: int
    approved: int

    @property
    def acceptance_rate(self) -> float | None:
        return rate(self.approved, self.reviewed)


@dataclass(frozen=True)
class PlanningMetrics:
    """The metrics of one sprint planning, calculated from its records.

    The iterations of a step count every proposal of the agent, also the ones the rules sent back; they and approved
    are None while the agent proposed nothing in that step. The estimates are empty, and estimation_deviation is None,
    until the human approves the selection; task_acceptance_rate is None while no tasks were reviewed. task_hours has
    only the stories whose tasks the human approved.
    """

    product_owner: AgentCost
    developer: AgentCost
    human_clarifications: int
    sprint_goal_iterations: int | None
    sprint_goal_approved: bool | None
    candidates_iterations: int | None
    candidates_approved: bool | None
    selection_iterations: int | None
    selection_approved: bool | None
    task_proposals_reviewed: int
    task_acceptance_rate: float | None
    tasks_per_story: list[StoryTaskReviews]
    estimates: list[StoryEstimate]
    estimation_deviation: float | None
    task_hours: list[StoryEstimate]
    task_hours_deviation: float | None


@dataclass(frozen=True)
class BurndownDay:
    """The hours of the sprint's tasks left on a day: ideal falls evenly to 0, remaining is None on days still to come."""

    day: date
    ideal: float
    remaining: float | None


@dataclass(frozen=True)
class SprintBurndownMetrics:
    """The burndown of the hours of the published tasks of a sprint, and how many of its tasks were completed.

    A task counts as completed when the human approved the code of its development by the sprint's last day; it burns
    its hours on that day. completion_rate is None while the sprint has no tasks.
    """

    start: date
    end: date
    total_hours: float
    tasks: int
    completed_tasks: int
    completion_rate: float | None
    burndown: list[BurndownDay]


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


def planning_metrics(records: list[Record]) -> PlanningMetrics:
    tasks_per_story = task_reviews_per_story(records)
    reviewed = sum(story.reviewed for story in tasks_per_story)
    estimates = story_estimates(records)
    hours = task_hours(records)
    return PlanningMetrics(
        product_owner=agent_cost(records, PRODUCT_OWNER),
        developer=agent_cost(records, DEVELOPER),
        human_clarifications=planning_clarifications(records),
        sprint_goal_iterations=iterations(records, SPRINT_GOAL),
        sprint_goal_approved=step_approved(records, SPRINT_GOAL),
        candidates_iterations=iterations(records, CANDIDATES),
        candidates_approved=step_approved(records, CANDIDATES),
        selection_iterations=iterations(records, SELECTION),
        selection_approved=step_approved(records, SELECTION),
        task_proposals_reviewed=reviewed,
        task_acceptance_rate=rate(sum(story.approved for story in tasks_per_story), reviewed),
        tasks_per_story=tasks_per_story,
        estimates=estimates,
        estimation_deviation=average([abs(estimate.deviation) for estimate in estimates]),
        task_hours=hours,
        task_hours_deviation=average([abs(story.deviation) for story in hours]),
    )


def agent_cost(records: list[Record], agent: str) -> AgentCost:
    runs = [run for run in of_kind(records, AGENT_RUN) if run["agent"] == agent]
    return AgentCost(tokens=tokens(runs), duration_s=duration(runs))


def iterations(records: list[Record], step: str) -> int | None:
    return len(proposals(records, step)) or None


def step_approved(records: list[Record], step: str) -> bool | None:
    """False when no proposal was approved, also when none reached the human because the rules sent them all back."""
    return bool(approved(records, step)) if proposals(records, step) else None


def planning_clarifications(records: list[Record]) -> int:
    """The questions the human saw: the answers to ask_human, and the "## Questions" of the answers they reviewed.

    The notes of the Developer reach the human in the review of its proposal: a proposal with problems goes back to
    the agent unseen, and nobody reviews the publication.
    """
    total, last_questions = 0, 0
    for record in records:
        if record["kind"] == HUMAN_ANSWER:
            total += len(record["questions"])
        elif record["kind"] == AGENT_RUN:
            last_questions = len(record.get("questions", []))
        elif record["kind"] == AGENT_PROPOSAL:
            if not record["problems"] and record["step"] != PUBLISH:
                total += last_questions
            last_questions = 0
    return total


def task_reviews_per_story(records: list[Record]) -> list[StoryTaskReviews]:
    """The reviews of the tasks of each story; the review names no story, so it is the one of the proposal before it.

    A story whose proposals all had problems was never reviewed: it has 0 reviews.
    """
    reviewed, accepted, story = {}, {}, None
    for record in records:
        if record["kind"] == AGENT_PROPOSAL and record["step"] == TASKS:
            story = record["story"]
            reviewed.setdefault(story, 0)
            accepted.setdefault(story, 0)
        elif record["kind"] == HUMAN_REVIEW and record["stage"] == TASKS and story is not None:
            reviewed[story] += 1
            accepted[story] += record["approved"]
    return [StoryTaskReviews(story, count, accepted[story]) for story, count in reviewed.items()]


def task_hours(records: list[Record]) -> list[StoryEstimate]:
    """The hours of all the tasks of each story in the first proposal the human reviewed and in the approved one."""
    first, approved_hours = {}, {}
    for story, hours, approved_tasks in reviewed_task_proposals(records):
        total = round(sum(hours), 3)
        first.setdefault(story, total)
        if approved_tasks:
            approved_hours[story] = total
    return [StoryEstimate(story, first[story], hours) for story, hours in approved_hours.items()]


def reviewed_task_proposals(records: list[Record]) -> list[tuple[str, list[float], bool]]:
    """Each proposal of tasks the human reviewed: its story, the hours of each task, and whether it was approved.

    The human reviews each proposal without problems right after it; the ones with problems go back unseen.
    """
    reviewed, story, hours = [], None, []
    for record in records:
        if record["kind"] == AGENT_PROPOSAL and record["step"] == TASKS:
            story = None if record["problems"] else record["story"]
            hours = [task["hours"] for task in record["proposal"].get("tasks", [])]
        elif record["kind"] == HUMAN_REVIEW and record["stage"] == TASKS and story is not None:
            reviewed.append((story, hours, record["approved"]))
    return reviewed


def story_estimates(records: list[Record]) -> list[StoryEstimate]:
    """The points of each story of the sprint in the first selection the human reviewed and in the approved one.

    A selection with problems goes back to the Developer before the human sees it, so it does not count. The candidates
    left out of the sprint do not count either.
    """
    reviewed = [proposal["proposal"] for proposal in proposals(records, SELECTION) if not proposal["problems"]]
    if not reviewed or not approved(records, SELECTION):
        return []
    first, last = reviewed[0]["story_points"], reviewed[-1]
    return [
        StoryEstimate(story, first[story], last["story_points"][story])
        for story in dict.fromkeys(last["selected"])
        if story in first
    ]


def sprint_burndown_metrics(
    planning_records: list[Record], development_records: dict[str, list[Record]], start: date, end: date, today: date
) -> SprintBurndownMetrics:
    """From the records of the sprint's planning and of the completed development of each task, by task key."""
    hours = published_task_hours(planning_records)
    total = round(sum(hours.values()), 3)
    finished_on = {key: completed_on(records) for key, records in development_records.items() if key in hours}
    completed = {key: on for key, on in finished_on.items() if on is not None and on <= end}
    days = (end - start).days
    burndown = []
    for offset in range(days + 1):
        day = start + timedelta(days=offset)
        burned = sum(hours[key] for key, on in completed.items() if on <= day)
        burndown.append(
            BurndownDay(
                day=day,
                ideal=round(total * (1 - offset / days), 3) if days else 0.0,
                remaining=round(total - burned, 3) if day <= today else None,
            )
        )
    return SprintBurndownMetrics(
        start=start,
        end=end,
        total_hours=total,
        tasks=len(hours),
        completed_tasks=len(completed),
        completion_rate=rate(len(completed), len(hours)),
        burndown=burndown,
    )


def published_task_hours(records: list[Record]) -> dict[str, float]:
    """The hours of each task the Developer published, by its key in the tracker.

    The keys of a story pair by position with the tasks the human approved for it; when their numbers differ, the
    story's hours are split evenly among its keys.
    """
    published = [proposal["proposal"] for proposal in proposals(records, PUBLISH) if not proposal["problems"]]
    if not published:
        return {}
    approved_hours = {story: hours for story, hours, approved_tasks in reviewed_task_proposals(records) if approved_tasks}
    task_hours_by_key = {}
    for story, keys in published[-1].get("stories", {}).items():
        if not keys:
            continue
        hours = approved_hours.get(story, [])
        if len(hours) != len(keys):
            hours = [round(sum(hours) / len(keys), 3)] * len(keys)
        task_hours_by_key.update(zip(keys, hours))
    return task_hours_by_key


def completed_on(records: list[Record]) -> date | None:
    """The local day the human approved the code of a development; None for one older than the records."""
    approvals = [review["at"] for review in reviews(records, "code") if review["approved"]]
    return datetime.fromisoformat(approvals[-1]).astimezone().date() if approvals else None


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


def average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None
