from agent_flow.domain.sprint_plan import format_points, selected_points
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.state import (
    PlanningState,
    candidate_items,
    current_story,
)

REVIEW_QUESTION = 'Reply "yes" to approve, or describe the changes you want.'


def problems_feedback(problems: list[str]) -> str:
    return "Your last answer breaks these rules. Fix them:\n" + "\n".join(f"- {problem}" for problem in problems)


def human_feedback(reply: str) -> str:
    return "The human reviewed your proposal and replied:\n" + reply


def goal_question(state: PlanningState) -> str:
    return "The Product Owner proposes this sprint goal:\n" + state["goal"] + "\n\n" + REVIEW_QUESTION


def candidates_question(state: PlanningState) -> str:
    titles = {item["key"]: item["summary"] for item in state["backlog"]}
    lines = ["Sprint goal: " + state["goal"], "", "The Product Owner proposes these stories to reach it:"]
    lines += [f"- {key} {titles[key]}" for key in state["candidates"]]
    lines += ["", "Next, the Developer estimates them and keeps the ones that fit the capacity."]
    return "\n".join(lines) + "\n\n" + REVIEW_QUESTION


def selection_question(state: PlanningState) -> str:
    selection = state["selection"]
    in_sprint, in_backlog = [], []
    for item in candidate_items(state):
        points = selection["story_points"][item["key"]]
        line = f"- {item['key']} {item['summary']}: {format_points(points)} points{points_change(item['story_points'], points)}"
        (in_sprint if item["key"] in selection["selected"] else in_backlog).append(line)
    lines = [
        "The Developer gave story points to the candidate stories.",
        "",
        f"In the sprint ({format_points(selected_points(selection))} of {state['capacity']} points):",
        *in_sprint,
    ]
    if in_backlog:
        lines += ["", "Stay in the backlog:", *in_backlog]
    return "\n".join(lines) + notes(state["selection_notes"]) + "\n\n" + REVIEW_QUESTION


def points_change(before: float | None, now: float) -> str:
    """Tells the human when the Developer estimated a story or changed the points it had."""
    if before is None:
        return " (estimated now)"
    if before != now:
        return f" (was {format_points(before)})"
    return ""


def tasks_question(state: PlanningState) -> str:
    story = current_story(state)
    points = state["selection"]["story_points"][story["key"]]
    position = f"story {state['story_index'] + 1} of {len(state['selection']['selected'])}"
    lines = [f"The Developer broke {story['key']} {story['summary']} ({format_points(points)} points, {position}) into tasks:"]
    for number, task in enumerate(state["tasks"], start=1):
        lines.append(f"{number}. {task['summary']} ({format_points(task['hours'])} h)")
        if task["description"]:
            lines.append(f"   {task['description']}")
        lines += [f"   - {criterion}" for criterion in task["acceptance_criteria"]]
    lines.append(f"Total: {format_points(sum(task['hours'] for task in state['tasks']))} hours.")
    return "\n".join(lines) + notes(state["task_notes"]) + "\n\n" + REVIEW_QUESTION


def developer_asks(state: PlanningState) -> str:
    """The pause while the Developer waits for answers; it names the step, which the planning screen reads."""
    if not state["selection_approved"]:
        return "The Developer needs your answers to estimate the candidate stories."
    story = current_story(state)
    position = f"story {state['story_index'] + 1} of {len(state['selection']['selected'])}"
    return f"The Developer needs your answers to break {story['key']} {story['summary']} ({position}) into tasks."


def notes(text: str) -> str:
    return "\n\nNotes from the Developer:\n" + text if text else ""
