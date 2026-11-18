from langgraph.graph import END, START, StateGraph

from agent_flow.application.ports import ChatModel, Developer, Workdir
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation.nodes import (
    human_help,
    make_ask_repo_url,
    make_changes_check,
    make_clone_repo,
    make_preparer,
    make_repo_limit_reached,
    make_repo_review,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation.routes import (
    clone_route,
    make_preparer_route,
    make_review_route,
    make_start_route,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation.state import RepoPreparationState


def build_repo_preparation_graph(
    developer: Developer, classifier: ChatModel, workdir: Workdir, max_iterations: int, checkpointer=None
):
    """Leave checkpointer as None when the graph is used as a subgraph, so it uses the parent's checkpointer."""
    builder = StateGraph(RepoPreparationState)

    builder.add_node("ask_repo_url", make_ask_repo_url(workdir))
    builder.add_node("clone_repo", make_clone_repo(workdir))
    builder.add_node("changes_check", make_changes_check(workdir))
    builder.add_node("preparer", make_preparer(developer, workdir))
    builder.add_node("human_help", human_help)
    builder.add_node("human_repo_review", make_repo_review(classifier))
    builder.add_node("repo_limit_reached", make_repo_limit_reached(max_iterations))

    builder.add_conditional_edges(START, make_start_route(workdir), ["changes_check", "ask_repo_url"])
    builder.add_edge("ask_repo_url", "clone_repo")
    builder.add_conditional_edges("clone_repo", clone_route, ["preparer", "ask_repo_url"])
    builder.add_edge("changes_check", "preparer")
    builder.add_conditional_edges(
        "preparer", make_preparer_route(max_iterations), ["human_repo_review", "human_help", "repo_limit_reached"]
    )
    builder.add_edge("human_help", "preparer")
    builder.add_conditional_edges("human_repo_review", make_review_route(max_iterations), ["preparer", "repo_limit_reached", END])
    builder.add_edge("repo_limit_reached", END)

    return builder.compile(checkpointer=checkpointer)
