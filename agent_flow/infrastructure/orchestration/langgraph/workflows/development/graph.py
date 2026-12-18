from langgraph.graph import END, START, StateGraph

from agent_flow.application.ports import ChatModel, Developer, PullRequests, TaskTracker, Workdir
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.nodes import (
    make_badly_specified,
    make_check_pull_request,
    make_code_review,
    make_coder,
    make_deliver,
    make_find_pull_request,
    make_plan_review,
    make_planner,
    make_pull_request_lookup_failed,
    make_pull_request_review,
    make_review_limit_reached,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.routes import (
    delivery_route,
    make_code_route,
    make_plan_route,
    pull_request_route,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.state import DevelopmentState


def build_development_graph(
    developer: Developer,
    classifier: ChatModel,
    max_iterations: int,
    checkpointer=None,
    max_questions: int = 0,
    *,
    pull_requests: PullRequests,
    tracker: TaskTracker,
    workdir: Workdir,
    settle_seconds: float = 5,
):
    """Leave checkpointer as None when the graph is used as a subgraph, so it uses the parent's checkpointer."""
    builder = StateGraph(DevelopmentState)

    builder.add_node("planner", make_planner(developer, max_questions))
    builder.add_node("human_plan_review", make_plan_review(classifier))
    builder.add_node("badly_specified", make_badly_specified(max_iterations))
    builder.add_node("coder", make_coder(developer, max_questions))
    builder.add_node("human_code_review", make_code_review(classifier))
    builder.add_node("review_limit_reached", make_review_limit_reached(max_iterations))
    builder.add_node("deliver", make_deliver(developer))
    builder.add_node("find_pull_request", make_find_pull_request(pull_requests, workdir, settle_seconds))
    builder.add_node("pull_request_lookup_failed", make_pull_request_lookup_failed())
    builder.add_node("pull_request_review", make_pull_request_review())
    builder.add_node("check_pull_request", make_check_pull_request(developer, pull_requests, tracker))

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "human_plan_review")
    builder.add_conditional_edges("human_plan_review", make_plan_route(max_iterations), ["planner", "badly_specified", "coder"])
    builder.add_edge("badly_specified", END)
    builder.add_edge("coder", "human_code_review")
    builder.add_conditional_edges("human_code_review", make_code_route(max_iterations), ["coder", "review_limit_reached", "deliver"])
    builder.add_edge("review_limit_reached", END)
    builder.add_edge("deliver", "find_pull_request")
    builder.add_conditional_edges(
        "find_pull_request", delivery_route, ["pull_request_review", "pull_request_lookup_failed", END]
    )
    builder.add_edge("pull_request_lookup_failed", "find_pull_request")
    builder.add_edge("pull_request_review", "check_pull_request")
    builder.add_conditional_edges("check_pull_request", pull_request_route, ["coder", "pull_request_review", END])

    return builder.compile(checkpointer=checkpointer)
