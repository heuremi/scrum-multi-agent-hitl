from langgraph.graph import END

from agent_flow.config import REPO_PREPARATION_MAX_ITERATIONS
from agent_flow.shared.git import is_git_root
from agent_flow.workflows.repo_preparation.state import RepoPreparationState


def make_start_route(workdir):
    def start_route(state: RepoPreparationState):
        if is_git_root(workdir):
            return "changes_check"
        return "ask_repo_url"

    return start_route


def clone_route(state: RepoPreparationState):
    if state["clone_error"] == "":
        return "preparer"
    if state["iterations"] >= REPO_PREPARATION_MAX_ITERATIONS:
        return "repo_limit_reached"
    return "ask_repo_url"


def preparer_route(state: RepoPreparationState):
    if state["repo_ready"]:
        return "human_repo_review"
    if state["iterations"] >= REPO_PREPARATION_MAX_ITERATIONS:
        return "repo_limit_reached"
    return "human_help"


def review_route(state: RepoPreparationState):
    if state["repo_approved"]:
        return END
    if state["iterations"] >= REPO_PREPARATION_MAX_ITERATIONS:
        return "repo_limit_reached"
    return "preparer"
