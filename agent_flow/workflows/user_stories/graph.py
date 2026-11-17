from langgraph.graph import END, START, StateGraph

from agent_flow.config import PO_MODEL
from agent_flow.shared.llm import get_chat_model
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.user_stories.nodes import ask_human, make_analyze_context, prepare_context, make_generate_stories
from agent_flow.workflows.user_stories.routes import questions_route
from agent_flow.workflows.user_stories.state import UserStoriesState


def build_user_stories_graph(model: ChatModel | None = None, checkpointer=None):
    if model is None:
        model = get_chat_model(PO_MODEL)

    builder = StateGraph(UserStoriesState)

    builder.add_node("prepare_context", prepare_context)
    builder.add_node("analyze_context", make_analyze_context(model))
    builder.add_node("ask_human", ask_human)
    builder.add_node("generate_stories", make_generate_stories(model))

    builder.add_edge(START, "prepare_context")
    builder.add_edge("prepare_context", "analyze_context")
    builder.add_conditional_edges("analyze_context", questions_route, ["ask_human", "generate_stories"])
    builder.add_edge("ask_human", "generate_stories")
    builder.add_edge("generate_stories", END)

    return builder.compile(checkpointer=checkpointer)