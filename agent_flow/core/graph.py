from langgraph.graph import END, START, StateGraph

from agent_flow.core.checkpointer import get_checkpointer
from agent_flow.core.state import ProjectState
from agent_flow.workflows.development import build_development_graph, initial_development_state


def make_development_node(development_graph):

    def run_development(state: ProjectState):
        result = development_graph.invoke(initial_development_state(state["task"]))
        return {"development": result, "outcome": result["outcome"], "summary": result["summary"]}

    return run_development


def build_graph(checkpointer=None, development_graph=None):
    if checkpointer is None:
        checkpointer = get_checkpointer()
    if development_graph is None:
        development_graph = build_development_graph()

    builder = StateGraph(ProjectState)

    builder.add_node("development", make_development_node(development_graph))

    builder.add_edge(START, "development")
    builder.add_edge("development", END)

    return builder.compile(checkpointer=checkpointer)
