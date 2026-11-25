from typing import TypedDict

from agent_flow.domain.story import numbered

# One working day: the Scrum Guide suggests work items of one day or less.
MAX_TASK_HOURS = 8


class BacklogItem(TypedDict):
    """A story of the product backlog, as the tracker has it."""

    key: str
    summary: str
    description: str
    story_points: float | None


class Selection(TypedDict):
    """The points of every candidate story and the stories that fit the sprint, proposed by the Developer."""

    story_points: dict[str, float]
    selected: list[str]


class TaskDraft(TypedDict):
    """A task of a story, written by the Developer."""

    summary: str
    description: str
    acceptance_criteria: list[str]
    hours: float


class PlannedStory(TypedDict):
    key: str
    story_points: float
    tasks: list[TaskDraft]


class SprintPlan(TypedDict):
    """The approved plan, as it is published to the tracker."""

    goal: str
    stories: list[PlannedStory]


def goal_problems(goal: str) -> list[str]:
    return [] if goal.strip() else ["The sprint goal is empty."]


def candidate_problems(candidates: list[str], backlog: list[BacklogItem]) -> list[str]:
    if not candidates:
        return ["Choose at least one candidate story."]
    keys = {item["key"] for item in backlog}
    unknown = [key for key in candidates if key not in keys]
    if unknown:
        return ["These stories are not in the backlog: " + ", ".join(unknown) + "."]
    return []


def selection_problems(selection: Selection, candidates: list[str], capacity: int) -> list[str]:
    problems = []
    if not selection["selected"]:
        problems.append("Select at least one story.")
    repeated = [key for key in dict.fromkeys(selection["selected"]) if selection["selected"].count(key) > 1]
    if repeated:
        problems.append("Select each story only once: " + ", ".join(repeated) + ".")
    outside = [key for key in selection["selected"] if key not in candidates]
    if outside:
        problems.append("Only candidate stories can be selected, not " + ", ".join(outside) + ".")
    missing = [key for key in candidates if key not in selection["story_points"]]
    if missing:
        problems.append("Give story points to every candidate story. Missing: " + ", ".join(missing) + ".")
    not_positive = [key for key, points in selection["story_points"].items() if points <= 0]
    if not_positive:
        problems.append("Story points must be more than 0: " + ", ".join(not_positive) + ".")
    total = selected_points(selection)
    if total > capacity:
        problems.append(
            f"The selected stories add up to {format_points(total)} points, more than the capacity of {capacity}. "
            "Select fewer stories."
        )
    return problems


def task_problems(tasks: list[TaskDraft]) -> list[str]:
    if not tasks:
        return ["Break the story into at least one task."]
    problems = []
    for number, task in enumerate(tasks, start=1):
        if not task["summary"].strip():
            problems.append(f"Task {number} has no summary.")
        if not 0 < task["hours"] <= MAX_TASK_HOURS:
            problems.append(
                f"Task {number} takes {format_points(task['hours'])} hours. "
                f"Each task must take more than 0 and at most {MAX_TASK_HOURS} hours: split bigger tasks."
            )
        if not any(criterion.strip() for criterion in task["acceptance_criteria"]):
            problems.append(f"Task {number} has no acceptance criteria.")
    return problems


def selected_points(selection: Selection) -> float:
    return sum(selection["story_points"].get(key, 0) for key in dict.fromkeys(selection["selected"]))


def format_points(points: float) -> str:
    """5.0 as "5", 0.5 as "0.5"."""
    return f"{points:g}"


def format_backlog_item(item: BacklogItem) -> str:
    """The story as text, for the agents and the human."""
    points = "not estimated" if item["story_points"] is None else format_points(item["story_points"])
    lines = [f"[{item['key']}] {item['summary']}", f"Story points: {points}"]
    if item["description"].strip():
        lines += ["", item["description"].strip()]
    return "\n".join(lines)


def task_description(task: TaskDraft) -> str:
    """The task's description with its acceptance criteria, as the tracker shows it."""
    return task["description"].strip() + "\n\nAcceptance criteria:\n" + numbered(task["acceptance_criteria"])
