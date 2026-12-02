from langgraph.graph import END, START, StateGraph

from agent_flow.application.ports import ChatModel, Developer, ProductOwner
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.nodes import (
    completed,
    make_candidates_proposer,
    make_candidates_review,
    make_estimator,
    make_goal_proposer,
    make_goal_review,
    make_limit_reached,
    make_publisher,
    make_selection_review,
    make_task_writer,
    make_tasks_review,
    next_story,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.routes import (
    LIMIT_NODE,
    make_proposal_route,
    make_review_route,
    more_stories,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.state import PlanningState


def build_planning_graph(
    product_owner: ProductOwner,
    developer: Developer,
    classifier: ChatModel,
    max_iterations: int,
    checkpointer=None,
    max_questions: int = 0,
):
    """In each step an agent proposes, the rules check it and the human reviews it; then the Developer publishes the plan."""
    builder = StateGraph(PlanningState)

    builder.add_node("propose_goal", make_goal_proposer(product_owner))
    builder.add_node("human_goal_review", make_goal_review(classifier))
    builder.add_node("propose_candidates", make_candidates_proposer(product_owner))
    builder.add_node("human_candidates_review", make_candidates_review(classifier))
    builder.add_node("estimate", make_estimator(developer, max_questions))
    builder.add_node("human_selection_review", make_selection_review(classifier))
    builder.add_node("break_down", make_task_writer(developer, max_questions))
    builder.add_node("human_tasks_review", make_tasks_review(classifier))
    builder.add_node("next_story", next_story)
    builder.add_node("publish", make_publisher(developer))
    builder.add_node("completed", completed)
    builder.add_node(LIMIT_NODE, make_limit_reached(max_iterations))

    builder.add_edge(START, "propose_goal")
    builder.add_conditional_edges(
        "propose_goal",
        make_proposal_route("goal_iterations", max_iterations, review="human_goal_review", again="propose_goal"),
        ["human_goal_review", "propose_goal", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "human_goal_review",
        make_review_route("goal_approved", "goal_iterations", max_iterations, done="propose_candidates", again="propose_goal"),
        ["propose_candidates", "propose_goal", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "propose_candidates",
        make_proposal_route(
            "candidates_iterations", max_iterations, review="human_candidates_review", again="propose_candidates"
        ),
        ["human_candidates_review", "propose_candidates", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "human_candidates_review",
        make_review_route(
            "candidates_approved", "candidates_iterations", max_iterations, done="estimate", again="propose_candidates"
        ),
        ["estimate", "propose_candidates", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "estimate",
        make_proposal_route("selection_iterations", max_iterations, review="human_selection_review", again="estimate"),
        ["human_selection_review", "estimate", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "human_selection_review",
        make_review_route("selection_approved", "selection_iterations", max_iterations, done="break_down", again="estimate"),
        ["break_down", "estimate", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "break_down",
        make_proposal_route("task_iterations", max_iterations, review="human_tasks_review", again="break_down"),
        ["human_tasks_review", "break_down", LIMIT_NODE],
    )
    builder.add_conditional_edges(
        "human_tasks_review",
        make_review_route("tasks_approved", "task_iterations", max_iterations, done="next_story", again="break_down"),
        ["next_story", "break_down", LIMIT_NODE],
    )
    builder.add_conditional_edges("next_story", more_stories, ["break_down", "publish"])
    builder.add_conditional_edges(
        "publish",
        make_proposal_route("publish_iterations", max_iterations, review="completed", again="publish"),
        ["completed", "publish", LIMIT_NODE],
    )
    builder.add_edge("completed", END)
    builder.add_edge(LIMIT_NODE, END)

    return builder.compile(checkpointer=checkpointer)
