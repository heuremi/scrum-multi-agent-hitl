from typing import TypedDict

# Values of RepoPreparationState["outcome"], set by the preparer after each check.
REPO_READY = "repo_ready"
REPO_NOT_READY = "repo_not_ready"


class RepoPreparationState(TypedDict):
    task: str
    developer_session: str | None

    preparer_output: str
    repo_ready: bool
    repo_detail: str
    feedback: str
    iterations: int

    outcome: str
    summary: str


def initial_repo_preparation_state(task):
    return {
        "task": task,
        "developer_session": None,
        "preparer_output": "",
        "repo_ready": False,
        "repo_detail": "",
        "feedback": "",
        "iterations": 0,
        "outcome": "",
        "summary": "",
    }
