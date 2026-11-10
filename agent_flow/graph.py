from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.agents.developer import build_developer_graph


# Temporary entry point: in phase 3 core/graph.py replaces it and adds the Developer as a subgraph.
def build_graph():
    return build_developer_graph(checkpointer=InMemorySaver())
