"""Read the JSON block that ends the Developer's answers."""

import json
import re

from agent_flow.domain.sprint_plan import Selection, TaskDraft
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.state import Publication

FENCED_BLOCK = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)  # ```json, ```JSON or ```

NO_JSON = "Your answer has no valid JSON block. End it with the JSON block you were asked for."
SELECTION_SHAPE = 'The JSON block must have "story_points" (story key -> number) and "selected" (list of story keys).'
TASKS_SHAPE = (
    'The JSON block must have "tasks": a list where each task has "summary" (text), "description" (text), '
    '"acceptance_criteria" (list of texts) and "hours" (number).'
)
PUBLICATION_SHAPE = (
    'The JSON block must have "sprint_id" (the id of the sprint you created) and "stories" '
    "(story key -> list of the keys of the tasks you created)."
)


def read_selection(text: str) -> tuple[Selection | None, str, list[str]]:
    """The selection, the notes written before it, and what is wrong with the block."""
    notes, data = split_answer(text)
    if data is None:
        return None, notes, [NO_JSON]
    points, selected = data.get("story_points"), data.get("selected")
    if not (
        isinstance(points, dict)
        and all(isinstance(key, str) and is_number(value) for key, value in points.items())
        and isinstance(selected, list)
        and all(isinstance(key, str) for key in selected)
    ):
        return None, notes, [SELECTION_SHAPE]
    selection: Selection = {
        "story_points": {key.strip(): float(value) for key, value in points.items()},
        "selected": [key.strip() for key in selected],
    }
    return selection, notes, []


def read_tasks(text: str) -> tuple[list[TaskDraft] | None, str, list[str]]:
    """The tasks, the notes written before them, and what is wrong with the block."""
    notes, data = split_answer(text)
    if data is None:
        return None, notes, [NO_JSON]
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not all(is_task(task) for task in tasks):
        return None, notes, [TASKS_SHAPE]
    drafts: list[TaskDraft] = [
        {
            "summary": task["summary"].strip(),
            "description": task.get("description", "").strip(),
            "acceptance_criteria": [criterion.strip() for criterion in task["acceptance_criteria"]],
            "hours": float(task["hours"]),
        }
        for task in tasks
    ]
    return drafts, notes, []


def read_publication(text: str) -> tuple[Publication | None, str, list[str]]:
    """What the Developer published, the notes written before it, and what is wrong with the block."""
    notes, data = split_answer(text)
    if data is None:
        return None, notes, [NO_JSON]
    sprint_id, stories = data.get("sprint_id"), data.get("stories")
    if not (
        (isinstance(sprint_id, str) and sprint_id.strip() or is_number(sprint_id))
        and isinstance(stories, dict)
        and all(
            isinstance(key, str) and isinstance(tasks, list) and all(isinstance(task, str) for task in tasks)
            for key, tasks in stories.items()
        )
    ):
        return None, notes, [PUBLICATION_SHAPE]
    publication: Publication = {
        "sprint_id": str(sprint_id).strip(),
        "stories": {key.strip(): [task.strip() for task in tasks] for key, tasks in stories.items()},
    }
    return publication, notes, []


def split_answer(text: str) -> tuple[str, dict | None]:
    """The text before the last JSON object of the answer, and that object (None when there is none)."""
    for match in reversed(list(FENCED_BLOCK.finditer(text))):
        data = load_object(match.group(1))
        if data is not None:
            return text[: match.start()].strip(), data
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        data = load_object(text[start : end + 1])
        if data is not None:
            return text[:start].strip(), data
    return text.strip(), None


def load_object(text: str) -> dict | None:
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_task(task) -> bool:
    return (
        isinstance(task, dict)
        and isinstance(task.get("summary"), str)
        and isinstance(task.get("description", ""), str)
        and isinstance(task.get("acceptance_criteria"), list)
        and all(isinstance(criterion, str) for criterion in task["acceptance_criteria"])
        and is_number(task.get("hours"))
    )
