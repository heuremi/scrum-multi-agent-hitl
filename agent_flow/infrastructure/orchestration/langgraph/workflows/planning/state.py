from agent_flow.domain.sprint_plan import BacklogItem, Selection, SprintPlan, TaskDraft
from agent_flow.infrastructure.orchestration.langgraph.records import Recorded


class PlanningState(Recorded):
    capacity: int
    backlog: list[BacklogItem]
    developer_session: str | None
    problems: list[str]  # what the rules found in the last proposal

    goal: str | None
    goal_feedback: str
    goal_iterations: int
    goal_approved: bool

    candidates: list[str] | None  # keys of the backlog stories that serve the goal
    candidates_feedback: str
    candidates_iterations: int
    candidates_approved: bool

    selection: Selection | None
    selection_notes: str
    selection_feedback: str
    selection_iterations: int
    selection_approved: bool

    story_index: int  # position in the selection of the story being broken down
    tasks: list[TaskDraft]
    task_notes: str
    task_feedback: str
    task_iterations: int
    tasks_approved: bool
    approved_tasks: dict[str, list[TaskDraft]]  # story key -> its approved tasks

    outcome: str
    summary: str


def initial_planning_state(backlog: list[BacklogItem], capacity: int) -> PlanningState:
    return {
        "capacity": capacity,
        "backlog": backlog,
        "developer_session": None,
        "problems": [],
        "goal": None,
        "goal_feedback": "",
        "goal_iterations": 0,
        "goal_approved": False,
        "candidates": None,
        "candidates_feedback": "",
        "candidates_iterations": 0,
        "candidates_approved": False,
        "selection": None,
        "selection_notes": "",
        "selection_feedback": "",
        "selection_iterations": 0,
        "selection_approved": False,
        "story_index": 0,
        "tasks": [],
        "task_notes": "",
        "task_feedback": "",
        "task_iterations": 0,
        "tasks_approved": False,
        "approved_tasks": {},
        "outcome": "",
        "summary": "",
        "records": [],
    }


def candidate_items(state: PlanningState) -> list[BacklogItem]:
    """The approved candidate stories, in backlog order."""
    candidates = set(state["candidates"])
    return [item for item in state["backlog"] if item["key"] in candidates]


def current_story(state: PlanningState) -> BacklogItem:
    key = state["selection"]["selected"][state["story_index"]]
    return next(item for item in state["backlog"] if item["key"] == key)


def sprint_plan(state: PlanningState) -> SprintPlan:
    selection = state["selection"]
    return {
        "goal": state["goal"],
        "stories": [
            {"key": key, "story_points": selection["story_points"][key], "tasks": state["approved_tasks"][key]}
            for key in selection["selected"]
        ],
    }
