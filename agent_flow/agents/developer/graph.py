from langgraph.graph import END, START, StateGraph

from agent_flow.agents.developer.nodes import (
    badly_specified,
    completed,
    make_code_review,
    make_coder,
    make_plan_review,
    make_planner,
    review_limit_reached,
)
from agent_flow.agents.developer.routes import code_route, plan_route
from agent_flow.agents.developer.state import DeveloperState
from agent_flow.config import WORKDIR
from agent_flow.shared.opencode import OpenCodeRunner
from agent_flow.shared.ports import ChatModel, CodeRunner


def build_developer_graph(
    code_runner: CodeRunner | None = None,
    classifier: ChatModel | None = None,
    workdir=WORKDIR,
    checkpointer=None,
):
    """Compile the Developer agent graph.

    Leave checkpointer as None when the graph is used as a subgraph,
    so it uses the parent's checkpointer.
    """
    if code_runner is None:
        code_runner = OpenCodeRunner(workdir=workdir)

    builder = StateGraph(DeveloperState)

    builder.add_node("planner", make_planner(code_runner))
    builder.add_node("human_plan_review", make_plan_review(classifier))
    builder.add_node("badly_specified", badly_specified)
    builder.add_node("coder", make_coder(code_runner))
    builder.add_node("human_code_review", make_code_review(workdir, classifier))
    builder.add_node("review_limit_reached", review_limit_reached)
    builder.add_node("completed", completed)

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "human_plan_review")
    builder.add_conditional_edges("human_plan_review", plan_route, ["planner", "badly_specified", "coder"])
    builder.add_edge("badly_specified", END)
    builder.add_edge("coder", "human_code_review")
    builder.add_conditional_edges("human_code_review", code_route, ["coder", "review_limit_reached", "completed"])
    builder.add_edge("review_limit_reached", END)
    builder.add_edge("completed", END)

    return builder.compile(checkpointer=checkpointer)
