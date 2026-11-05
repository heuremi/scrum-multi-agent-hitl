from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from agent_flow.config import MAX_ITERATIONS
from agent_flow.nodes import (
    badly_specified,
    coder,
    human_code_review,
    human_plan_review,
    planner,
    review_limit_reached,
)
from agent_flow.state import State


def plan_route(state: State):
    if state["plan_approved"]:
        return "coder"
    if state["plan_iterations"] >= MAX_ITERATIONS:
        return "badly_specified"
    return "planner"


def code_route(state: State):
    if state["code_approved"]:
        return END
    if state["code_iterations"] >= MAX_ITERATIONS:
        return "review_limit_reached"
    return "coder"


def build_graph():
    builder = StateGraph(State)

    builder.add_node("planner", planner)
    builder.add_node("human_plan_review", human_plan_review)
    builder.add_node("badly_specified", badly_specified)
    builder.add_node("coder", coder)
    builder.add_node("human_code_review", human_code_review)
    builder.add_node("review_limit_reached", review_limit_reached)

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "human_plan_review")
    builder.add_conditional_edges("human_plan_review", plan_route, ["planner", "badly_specified", "coder"])
    builder.add_edge("badly_specified", END)
    builder.add_edge("coder", "human_code_review")
    builder.add_conditional_edges("human_code_review", code_route, ["coder", "review_limit_reached", END])
    builder.add_edge("review_limit_reached", END)

    return builder.compile(checkpointer=InMemorySaver())
