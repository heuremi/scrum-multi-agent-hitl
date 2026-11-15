from typing import TypedDict

# Values of RepoPreparationState["outcome"]: ready only when the check passes and the human confirms.
REPO_READY = "repo_ready"
REPO_NOT_READY = "repo_not_ready"


class RepoPreparationState(TypedDict):
    task: str
    developer_session: str | None

    repo_url: str
    clone_error: str

    preparer_output: str
    preparer_success: bool
    repo_ready: bool
    repo_detail: str
    repo_approved: bool
    feedback: str
    iterations: int

    outcome: str
    summary: str


def initial_repo_preparation_state(task):
    return {
        "task": task,
        "developer_session": None,
        "repo_url": "",
        "clone_error": "",
        "preparer_output": "",
        "preparer_success": False,
        "repo_ready": False,
        "repo_detail": "",
        "repo_approved": False,
        "feedback": "",
        "iterations": 0,
        "outcome": "",
        "summary": "",
    }
