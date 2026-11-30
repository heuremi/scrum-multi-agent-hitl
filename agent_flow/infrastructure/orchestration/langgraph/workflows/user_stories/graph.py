from langgraph.graph import END, START, StateGraph

from agent_flow.application.ports import ProductOwner
from agent_flow.domain.story_run import Flow
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.nodes import (
    answer_question,
    ask_human,
    make_add_story,
    make_analyze_context,
    make_generate_stories,
    make_propose_product_goal,
    make_publish_stories,
    make_refine_story,
    make_review_story,
    review_product_goal,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.routes import (
    flow_route,
    product_goal_route,
    questions_route,
    review_route,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import (
    AddInput,
    AddState,
    GenerateInput,
    GenerateState,
    ReviewInput,
    ReviewState,
    UserStoriesState,
)

REVIEW_NODES = ["answer_question", "refine_story", "review_story"]
PUBLISH = "publish"


def build_review_graph(product_owner: ProductOwner, max_refinements: int):
    """For each story of the run, in order: the human answers its questions, then approves, rejects or refines it."""
    builder = StateGraph(ReviewState, input_schema=ReviewInput)

    builder.add_node("answer_question", answer_question)
    builder.add_node("refine_story", make_refine_story(product_owner))
    builder.add_node("review_story", make_review_story(max_refinements))

    builder.add_conditional_edges(START, review_route, REVIEW_NODES + [END])
    for node in REVIEW_NODES:
        builder.add_conditional_edges(node, review_route, REVIEW_NODES + [END])

    return builder.compile()


def build_generate_graph(product_owner: ProductOwner, max_refinements: int, checkpointer=None):
    builder = StateGraph(GenerateState, input_schema=GenerateInput)

    builder.add_node("analyze_context", make_analyze_context(product_owner))
    builder.add_node("ask_human", ask_human)
    builder.add_node("propose_product_goal", make_propose_product_goal(product_owner))
    builder.add_node("review_product_goal", review_product_goal)
    builder.add_node("generate_stories", make_generate_stories(product_owner))
    builder.add_node("review_stories", build_review_graph(product_owner, max_refinements))

    builder.add_edge(START, "analyze_context")
    builder.add_conditional_edges("analyze_context", questions_route, ["ask_human", "propose_product_goal"])
    builder.add_edge("ask_human", "propose_product_goal")
    builder.add_edge("propose_product_goal", "review_product_goal")
    builder.add_conditional_edges("review_product_goal", product_goal_route, ["propose_product_goal", "generate_stories"])
    builder.add_edge("generate_stories", "review_stories")
    builder.add_edge("review_stories", END)

    return builder.compile(checkpointer=checkpointer)


def build_add_graph(product_owner: ProductOwner, max_refinements: int, checkpointer=None):
    builder = StateGraph(AddState, input_schema=AddInput)

    builder.add_node("add_story", make_add_story(product_owner))
    builder.add_node("review_stories", build_review_graph(product_owner, max_refinements))

    builder.add_edge(START, "add_story")
    builder.add_edge("add_story", "review_stories")
    builder.add_edge("review_stories", END)

    return builder.compile(checkpointer=checkpointer)


def build_refine_graph(product_owner: ProductOwner, max_refinements: int, checkpointer=None):
    """The story comes reopened with the human's feedback, so the review refines it first."""
    builder = StateGraph(ReviewState, input_schema=ReviewInput)

    builder.add_node("review_stories", build_review_graph(product_owner, max_refinements))

    builder.add_edge(START, "review_stories")
    builder.add_edge("review_stories", END)

    return builder.compile(checkpointer=checkpointer)


def build_user_stories_graph(product_owner: ProductOwner, max_refinements: int, checkpointer=None):
    """Routes each run to its flow, so one graph (and one thread_id) holds every run; then the PO publishes."""
    builder = StateGraph(UserStoriesState)

    builder.add_node(Flow.GENERATE, build_generate_graph(product_owner, max_refinements))
    builder.add_node(Flow.ADD, build_add_graph(product_owner, max_refinements))
    builder.add_node(Flow.REFINE, build_refine_graph(product_owner, max_refinements))
    builder.add_node(PUBLISH, make_publish_stories(product_owner))

    builder.add_conditional_edges(START, flow_route, list(Flow))
    for flow in Flow:
        builder.add_edge(flow, PUBLISH)
    builder.add_edge(PUBLISH, END)

    return builder.compile(checkpointer=checkpointer)
