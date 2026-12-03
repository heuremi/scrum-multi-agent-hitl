from dataclasses import dataclass

from agent_flow.domain.agent_run import Usage
from agent_flow.domain.metrics.common import (
    approved,
    average,
    duration,
    human_clarifications,
    proposals,
    rate,
    reviews,
    tokens,
)
from agent_flow.domain.product_goal import PRODUCT_GOAL
from agent_flow.domain.records import Record
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, REJECTED
from agent_flow.domain.story_run import Flow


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


def of_flow(records: list[Record], flow: Flow) -> list[Record]:
    return [record for record in records if record.get("workflow") == flow]
