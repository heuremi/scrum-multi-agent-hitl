from langgraph.graph import END, START, StateGraph

from agent_flow.agents.developer import build_developer_graph
from agent_flow.core.checkpointer import get_checkpointer
from agent_flow.core.state import ProjectState


def make_developer_node(developer_graph):
    """Adapter between the global ProjectState and the Developer's own state.
    """

    def run_developer(state: ProjectState):
        result = developer_graph.invoke(state["developer"])
        return {"developer": result, "outcome": result["outcome"], "summary": result["summary"]}

    return run_developer


def build_graph(checkpointer=None, developer_graph=None):
    if checkpointer is None:
        checkpointer = get_checkpointer()
    if developer_graph is None:
        developer_graph = build_developer_graph()

    builder = StateGraph(ProjectState)

    builder.add_node("developer", make_developer_node(developer_graph))

    builder.add_edge(START, "developer")
    builder.add_edge("developer", END)

    return builder.compile(checkpointer=checkpointer)
