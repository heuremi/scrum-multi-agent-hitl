from langgraph.graph import END

from agent_flow.application.ports import Workdir
from agent_flow.domain.review import DONE, LIMIT_REACHED, RETRY, decide_after_attempt
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation.state import RepoPreparationState


def make_start_route(workdir: Workdir):
    def start_route(state: RepoPreparationState):
        if workdir.is_repository_root():
            return "changes_check"
        return "ask_repo_url"

    return start_route


def clone_route(state: RepoPreparationState):
    if state["clone_error"] == "":
        return "preparer"
    return "ask_repo_url"


def make_preparer_route(max_iterations):
    targets = {DONE: "human_repo_review", LIMIT_REACHED: "repo_limit_reached", RETRY: "human_help"}

    def preparer_route(state: RepoPreparationState):
        return targets[decide_after_attempt(state["repo_ready"], state["iterations"], max_iterations)]

    return preparer_route


def make_review_route(max_iterations):
    targets = {DONE: END, LIMIT_REACHED: "repo_limit_reached", RETRY: "preparer"}

    def review_route(state: RepoPreparationState):
        return targets[decide_after_attempt(state["repo_approved"], state["iterations"], max_iterations)]

    return review_route
