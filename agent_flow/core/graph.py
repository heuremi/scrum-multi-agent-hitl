from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from agent_flow.core.state import ProjectState
from agent_flow.workflows.development import build_development_graph, initial_development_state
from agent_flow.workflows.records import split_records
from agent_flow.workflows.repo_preparation import (
    REPO_READY,
    build_repo_preparation_graph,
    initial_repo_preparation_state,
)


def make_repo_preparation_node(repo_preparation_graph):

    def run_repo_preparation(state: ProjectState):
        result = repo_preparation_graph.invoke(initial_repo_preparation_state(state["task"]))
        return {"repo_preparation": result, "outcome": result["outcome"], "summary": result["summary"]}

    return run_repo_preparation


def make_development_node(development_graph):

    def run_development(state: ProjectState):
        result = development_graph.invoke(initial_development_state(state["task"]))
        development, records = split_records(result, "development")
        return {"development": development, "records": records, "outcome": result["outcome"], "summary": result["summary"]}

    return run_development


def repo_route(state: ProjectState):
    if state["outcome"] == REPO_READY:
        return "development"
    return END


def build_graph(checkpointer=None, development_graph=None, repo_preparation_graph=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()
    if development_graph is None:
        development_graph = build_development_graph()
    if repo_preparation_graph is None:
        repo_preparation_graph = build_repo_preparation_graph()

    builder = StateGraph(ProjectState)

    builder.add_node("prepare_repo", make_repo_preparation_node(repo_preparation_graph))
    builder.add_node("development", make_development_node(development_graph))

    builder.add_edge(START, "prepare_repo")
    builder.add_conditional_edges("prepare_repo", repo_route, ["development", END])
    builder.add_edge("development", END)

    return builder.compile(checkpointer=checkpointer)
