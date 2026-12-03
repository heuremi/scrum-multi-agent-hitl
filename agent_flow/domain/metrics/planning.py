from dataclasses import dataclass

from agent_flow.domain.agent_run import Usage
from agent_flow.domain.metrics.common import approved, average, duration, of_kind, proposals, rate, tokens
from agent_flow.domain.records import AGENT_PROPOSAL, AGENT_RUN, HUMAN_ANSWER, HUMAN_REVIEW, Record

PRODUCT_OWNER = "product_owner"
DEVELOPER = "developer"
SPRINT_GOAL = "goal"
CANDIDATES = "candidates"
SELECTION = "selection"
TASKS = "tasks"
PUBLISH = "publish"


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
