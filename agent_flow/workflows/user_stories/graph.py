from langgraph.graph import END, START, StateGraph

from agent_flow.config import PO_MOCK_JIRA_PATH, PO_MODEL
from agent_flow.shared.llm import get_chat_model
from agent_flow.shared.mock_jira import MockJira
from agent_flow.shared.ports import ChatModel, StoryTracker
from agent_flow.workflows.user_stories.nodes import (
    answer_question, ask_human, ask_missing_story, make_add_story, make_analyze_context,
    make_generate_stories, make_refine_story, make_save_stories, prepare_context, review_story,
)
from agent_flow.workflows.user_stories.routes import missing_story_route, questions_route, review_route
from agent_flow.workflows.user_stories.state import UserStoriesState


def build_user_stories_graph(model: ChatModel | None = None, checkpointer=None, tracker: StoryTracker | None = None):
    if model is None:
        model = get_chat_model(PO_MODEL)
    if tracker is None:
        tracker = MockJira(PO_MOCK_JIRA_PATH)

    builder = StateGraph(UserStoriesState)

    builder.add_node("prepare_context", prepare_context)
    builder.add_node("analyze_context", make_analyze_context(model))
    builder.add_node("ask_human", ask_human)
    builder.add_node("generate_stories", make_generate_stories(model))
    builder.add_node("review_story", review_story)
    builder.add_node("refine_story", make_refine_story(model))
    builder.add_node("answer_question", answer_question)
    builder.add_node("ask_missing_story", ask_missing_story)
    builder.add_node("add_story", make_add_story(model))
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
