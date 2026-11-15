from langgraph.graph import END, START, StateGraph

from agent_flow.agents.developer import Developer, OpenCodeDeveloper
from agent_flow.config import WORKDIR
from agent_flow.workflows.repo_preparation.nodes import human_help, make_changes_check, make_preparer
from agent_flow.workflows.repo_preparation.routes import preparer_route
from agent_flow.workflows.repo_preparation.state import RepoPreparationState


def build_repo_preparation_graph(developer: Developer | None = None, workdir=WORKDIR, checkpointer=None):
    """Compile the Repo Preparation workflow graph (checkpointer None when used as a subgraph)."""
    if developer is None:
        developer = OpenCodeDeveloper(workdir)

    builder = StateGraph(RepoPreparationState)

    builder.add_node("changes_check", make_changes_check(workdir))
    builder.add_node("preparer", make_preparer(developer, workdir))
    builder.add_node("human_help", human_help)

    builder.add_edge(START, "changes_check")
    builder.add_edge("changes_check", "preparer")
    builder.add_conditional_edges("preparer", preparer_route, [END, "human_help"])
    builder.add_edge("human_help", "preparer")

    return builder.compile(checkpointer=checkpointer)
