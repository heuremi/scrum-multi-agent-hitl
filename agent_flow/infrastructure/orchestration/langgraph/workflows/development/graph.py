from langgraph.graph import END, START, StateGraph

from agent_flow.application.ports import ChatModel, Developer
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.nodes import (
    make_badly_specified,
    make_code_review,
    make_coder,
    make_completed,
    make_plan_review,
    make_planner,
    make_review_limit_reached,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.routes import make_code_route, make_plan_route
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.state import DevelopmentState


def build_development_graph(
    developer: Developer, classifier: ChatModel, max_iterations: int, checkpointer=None, max_questions: int = 0
):
    """Leave checkpointer as None when the graph is used as a subgraph, so it uses the parent's checkpointer."""
    builder = StateGraph(DevelopmentState)

    builder.add_node("planner", make_planner(developer, max_questions))
    builder.add_node("human_plan_review", make_plan_review(classifier))
    builder.add_node("badly_specified", make_badly_specified(max_iterations))
    builder.add_node("coder", make_coder(developer, max_questions))
    builder.add_node("human_code_review", make_code_review(classifier))
    builder.add_node("review_limit_reached", make_review_limit_reached(max_iterations))
    builder.add_node("completed", make_completed(developer))

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "human_plan_review")
    builder.add_conditional_edges("human_plan_review", make_plan_route(max_iterations), ["planner", "badly_specified", "coder"])
    builder.add_edge("badly_specified", END)
    builder.add_edge("coder", "human_code_review")
    builder.add_conditional_edges("human_code_review", make_code_route(max_iterations), ["coder", "review_limit_reached", "completed"])
    builder.add_edge("review_limit_reached", END)
    builder.add_edge("completed", END)

    return builder.compile(checkpointer=checkpointer)
