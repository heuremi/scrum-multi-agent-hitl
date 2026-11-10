from typing import TypedDict

from agent_flow.agents.developer.state import DeveloperState, initial_developer_state


class ProjectState(TypedDict):
    """Global state of a session. Each agent keeps its own state in its own key."""

    task: str
    developer: DeveloperState


def initial_state(task):
    return {
        "task": task,
        "developer": initial_developer_state(task),
    }
