from typing import TypedDict

from agent_flow.workflows.development import DevelopmentState


class ProjectState(TypedDict):
    task: str
    outcome: str
    summary: str
    development: DevelopmentState | None


def initial_state(task):
    return {
        "task": task,
        "outcome": "",
        "summary": "",
        "development": None,
    }
