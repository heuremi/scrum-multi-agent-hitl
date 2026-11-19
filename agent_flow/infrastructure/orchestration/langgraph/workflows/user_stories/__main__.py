import argparse
import uuid
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent_flow.config import OPENROUTER_API_KEY, PO_MAX_REFINEMENTS, PO_MOCK_JIRA_PATH, PO_MODEL
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.chat_model.openrouter import build_openrouter_model
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import (
    build_user_stories_graph,
    initial_user_stories_state,
)
from agent_flow.infrastructure.story_tracker.mock_jira import MockJiraStoryTracker


def main():
    parser = argparse.ArgumentParser(description="Run the Product Owner flow (for testing).")
    parser.add_argument("--context", required=True, help="path to the context document")
    parser.add_argument("--instruction", required=True, help="what the student asks for")
    args = parser.parse_args()

    graph = build_user_stories_graph(
        product_owner=LangChainProductOwner(build_openrouter_model(PO_MODEL, api_key=OPENROUTER_API_KEY)),
        tracker=MockJiraStoryTracker(PO_MOCK_JIRA_PATH),
        max_refinements=PO_MAX_REFINEMENTS,
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    context = Path(args.context).read_text(encoding="utf-8")

    result = graph.invoke(initial_user_stories_state(args.instruction, context), config)
    while "__interrupt__" in result:
        print(result["__interrupt__"][0].value)
        reply = input("\nYour reply: ")
        result = graph.invoke(Command(resume=reply), config)

    print("\nResult:")
    print(result["summary"])


if __name__ == "__main__":
    main()
