from langgraph.graph import END, START, StateGraph

from agent_flow.agents.developer import Developer, OpenCodeDeveloper
from agent_flow.config import WORKDIR
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.repo_preparation.nodes import (
    human_help,
    make_ask_repo_url,
    make_changes_check,
    make_clone_repo,
    make_preparer,
    make_repo_review,
    repo_limit_reached,
)
from agent_flow.workflows.repo_preparation.routes import clone_route, make_start_route, preparer_route, review_route
from agent_flow.workflows.repo_preparation.state import RepoPreparationState


def build_repo_preparation_graph(
    developer: Developer | None = None,
    classifier: ChatModel | None = None,
    workdir=WORKDIR,
    checkpointer=None,
):
    """Compile the Repo Preparation workflow graph (checkpointer None when used as a subgraph)."""
    if developer is None:
        developer = OpenCodeDeveloper(workdir)

    builder = StateGraph(RepoPreparationState)

    builder.add_node("ask_repo_url", make_ask_repo_url(workdir))
    builder.add_node("clone_repo", make_clone_repo(workdir))
    builder.add_node("changes_check", make_changes_check(workdir))
    builder.add_node("preparer", make_preparer(developer, workdir))
    builder.add_node("human_help", human_help)
    builder.add_node("human_repo_review", make_repo_review(classifier))
    builder.add_node("repo_limit_reached", repo_limit_reached)

    builder.add_conditional_edges(START, make_start_route(workdir), ["changes_check", "ask_repo_url"])
    builder.add_edge("ask_repo_url", "clone_repo")
    builder.add_conditional_edges("clone_repo", clone_route, ["preparer", "ask_repo_url", "repo_limit_reached"])
    builder.add_edge("changes_check", "preparer")
    builder.add_conditional_edges("preparer", preparer_route, ["human_repo_review", "human_help", "repo_limit_reached"])
    builder.add_edge("human_help", "preparer")
    builder.add_conditional_edges("human_repo_review", review_route, ["preparer", "repo_limit_reached", END])
    builder.add_edge("repo_limit_reached", END)

    return builder.compile(checkpointer=checkpointer)
