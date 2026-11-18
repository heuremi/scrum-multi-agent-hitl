from langgraph.graph import END, START, StateGraph

from agent_flow.application.ports import ProductOwner, StoryTracker
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.nodes import (
    answer_question,
    ask_human,
    ask_missing_story,
    make_add_story,
    make_analyze_context,
    make_generate_stories,
    make_refine_story,
    make_review_story,
    make_save_stories,
    prepare_context,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.routes import (
    missing_story_route,
    questions_route,
    review_route,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import UserStoriesState


def build_user_stories_graph(
    product_owner: ProductOwner, tracker: StoryTracker, max_refinements: int, checkpointer=None
):
    builder = StateGraph(UserStoriesState)

    builder.add_node("prepare_context", prepare_context)
    builder.add_node("analyze_context", make_analyze_context(product_owner))
    builder.add_node("ask_human", ask_human)
    builder.add_node("generate_stories", make_generate_stories(product_owner))
    builder.add_node("review_story", make_review_story(max_refinements))
    builder.add_node("refine_story", make_refine_story(product_owner))
    builder.add_node("answer_question", answer_question)
    builder.add_node("ask_missing_story", ask_missing_story)
    builder.add_node("add_story", make_add_story(product_owner))
    builder.add_node("save_stories", make_save_stories(tracker))

    review_targets = ["answer_question", "refine_story", "review_story", "ask_missing_story"]

    builder.add_edge(START, "prepare_context")
    builder.add_edge("prepare_context", "analyze_context")
    builder.add_conditional_edges("analyze_context", questions_route, ["ask_human", "generate_stories"])
    builder.add_edge("ask_human", "generate_stories")
    builder.add_conditional_edges("generate_stories", review_route, review_targets)
    builder.add_conditional_edges("answer_question", review_route, review_targets)
    builder.add_conditional_edges("refine_story", review_route, review_targets)
    builder.add_conditional_edges("review_story", review_route, review_targets)
    builder.add_conditional_edges("ask_missing_story", missing_story_route, ["add_story", "save_stories"])
    builder.add_conditional_edges("add_story", review_route, review_targets)
    builder.add_edge("save_stories", END)

    return builder.compile(checkpointer=checkpointer)
