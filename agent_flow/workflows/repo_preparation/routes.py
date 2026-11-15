from langgraph.graph import END

from agent_flow.config import REPO_PREPARATION_MAX_ITERATIONS
from agent_flow.workflows.repo_preparation.state import RepoPreparationState


def preparer_route(state: RepoPreparationState):
    if state["repo_ready"]:
        return "human_repo_review"
    if state["iterations"] >= REPO_PREPARATION_MAX_ITERATIONS:
        return END
    return "human_help"


def review_route(state: RepoPreparationState):
    if state["repo_approved"] or state["iterations"] >= REPO_PREPARATION_MAX_ITERATIONS:
        return END
    return "preparer"
