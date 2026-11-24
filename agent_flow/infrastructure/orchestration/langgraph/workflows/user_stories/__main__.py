import argparse
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import WaitingForAnswer
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.config import OPENROUTER_API_KEY, PO_MAX_REFINEMENTS, PO_MOCK_JIRA_PATH, PO_MODEL
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from agent_flow.infrastructure.chat_model.openrouter import build_openrouter_model
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import build_user_stories_graph
from agent_flow.infrastructure.story_tracker.mock_jira import MockJiraStoryTracker


def main():
    parser = argparse.ArgumentParser(description="Run the Product Owner flow that generates the stories (for testing).")
    parser.add_argument("--context", required=True, help="path to the context document")
    parser.add_argument("--instruction", required=True, help="what the student asks for")
    args = parser.parse_args()

    graph = build_user_stories_graph(
        LangChainProductOwner(build_openrouter_model(PO_MODEL, api_key=OPENROUTER_API_KEY)),
        PO_MAX_REFINEMENTS,
        checkpointer=InMemorySaver(),
    )
    stories = UserStories(
        MemoryBacklogRepository(), LangGraphStoryWorkflow(graph), MockJiraStoryTracker(PO_MOCK_JIRA_PATH)
    )

    run = stories.generate(args.instruction, Path(args.context).read_text(encoding="utf-8"))
    while isinstance(run.step, WaitingForAnswer):
        print(run.step.question)
        run = stories.answer(run.id, input("\nYour reply: "))

    print(f"\nBacklog {run.step.backlog_id}:")
    print(run.step.summary)


if __name__ == "__main__":
    main()
