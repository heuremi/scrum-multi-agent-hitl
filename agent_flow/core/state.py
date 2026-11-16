from agent_flow.workflows.development import DevelopmentState
from agent_flow.workflows.records import Recorded
from agent_flow.workflows.repo_preparation import RepoPreparationState


class ProjectState(Recorded):
    task: str
    outcome: str
    summary: str
    repo_preparation: RepoPreparationState | None
    development: DevelopmentState | None


def initial_state(task):
    return {
        "task": task,
        "outcome": "",
        "summary": "",
        "repo_preparation": None,
        "development": None,
        "records": [],
    }
