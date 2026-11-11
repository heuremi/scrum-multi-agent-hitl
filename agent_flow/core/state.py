from typing import TypedDict

from agent_flow.agents.developer.state import DeveloperState, initial_developer_state


class ProjectState(TypedDict):
    """Global state of a session. Each agent keeps its own state in its own key.

    outcome and summary are the session result that interfaces show;
    they are filled when the flow ends.
    """

    task: str
    outcome: str
    summary: str
    developer: DeveloperState


def initial_state(task):
    return {
        "task": task,
        "outcome": "",
        "summary": "",
        "developer": initial_developer_state(task),
    }
