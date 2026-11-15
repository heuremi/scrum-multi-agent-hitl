from langgraph.graph import END

from agent_flow.config import REPO_PREPARATION_MAX_ITERATIONS
from agent_flow.workflows.repo_preparation.state import RepoPreparationState


def preparer_route(state: RepoPreparationState):
    if state["repo_ready"] or state["iterations"] >= REPO_PREPARATION_MAX_ITERATIONS:
        return END
    return "human_help"
