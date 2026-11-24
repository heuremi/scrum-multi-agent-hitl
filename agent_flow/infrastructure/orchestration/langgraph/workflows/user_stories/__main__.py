import argparse
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import WaitingForAnswer
from agent_flow.application.use_cases.user_stories import StoryRun, StoryRunFailed, UserStories
from agent_flow.config import (
    CHECKPOINT_BACKEND,
    OPENROUTER_API_KEY,
    PO_MAX_REFINEMENTS,
    PO_MOCK_JIRA_PATH,
    PO_MODEL,
    POSTGRES_URI,
)
from agent_flow.domain.backlog import BacklogNotFound, StoryNotFound
from agent_flow.domain.story import format_story
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from agent_flow.infrastructure.backlog_repository.postgres import PostgresBacklogRepository
from agent_flow.infrastructure.chat_model.openrouter import build_openrouter_model
from agent_flow.infrastructure.orchestration.langgraph.checkpointer import open_postgres_checkpointer
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import build_user_stories_graph
from agent_flow.infrastructure.story_tracker.mock_jira import MockJiraStoryTracker


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the Product Owner flows (for testing).")
    flows = parser.add_subparsers(dest="flow", required=True)

    generate = flows.add_parser("generate", help="write the stories of a new backlog")
    generate.add_argument("--context", required=True, help="path to the context document")
    generate.add_argument("--instruction", required=True, help="what the student asks for")

    add = flows.add_parser("add", help="add one story to a backlog")
    add.add_argument("--backlog", required=True, help="the backlog id")
    add.add_argument("--request", required=True, help="the story that is missing")

    refine = flows.add_parser("refine", help="refine one story of a backlog")
    refine.add_argument("--backlog", required=True, help="the backlog id")
    refine.add_argument("--story", required=True, help="the story id, for example US-2")
    refine.add_argument("--feedback", required=True, help="what to change")

    resume = flows.add_parser("resume", help="continue a run that stopped in the middle")
    resume.add_argument("--run", required=True, help="the run id")

    show = flows.add_parser("show", help="show the stories of a backlog")
    show.add_argument("--backlog", required=True, help="the backlog id")

    return parser.parse_args(argv)


@contextmanager
def open_backends():
    """The backlog repository and the checkpointer: in memory, or in Postgres to keep them between runs."""
    if CHECKPOINT_BACKEND == "memory":
        yield MemoryBacklogRepository(), InMemorySaver()
    elif CHECKPOINT_BACKEND == "postgres":
        if not POSTGRES_URI:
            sys.exit("POSTGRES_URI is not set in .env.")
        backlogs = PostgresBacklogRepository(POSTGRES_URI)
        backlogs.setup()
        with open_postgres_checkpointer(POSTGRES_URI) as checkpointer:
            yield backlogs, checkpointer
    else:
        raise ValueError(f"Unknown checkpoint backend: {CHECKPOINT_BACKEND!r}")


def start(stories: UserStories, args) -> StoryRun:
    if args.flow == "generate":
        return stories.generate(args.instruction, Path(args.context).read_text(encoding="utf-8"))
    if args.flow == "add":
        return stories.add(args.backlog, args.request)
    if args.flow == "refine":
        return stories.refine(args.backlog, args.story, args.feedback)
    return stories.retry(args.run)


def converse(stories: UserStories, run: StoryRun, ask=input) -> StoryRun:
    """Show each question and pass the human's reply until the stories are saved."""
    while isinstance(run.step, WaitingForAnswer):
        print(run.step.question)
        try:
            reply = ask("\nYour reply: ")
        except (KeyboardInterrupt, EOFError):
            raise StoryRunFailed(run.id) from None
        run = stories.answer(run.id, reply)
    return run


def show(backlogs, backlog_id):
    backlog = backlogs.get(backlog_id)
    print(f"Backlog {backlog.id}: {backlog.instruction}")
    for story in backlog.stories:
        print(f"\n--- {story['status']} {story['tracker_key']}".rstrip())
        print(format_story(story))


def main(argv=None):
    args = parse_args(argv)
    try:
        with open_backends() as (backlogs, checkpointer):
            if args.flow == "show":
                show(backlogs, args.backlog)
                return
            graph = build_user_stories_graph(
                LangChainProductOwner(build_openrouter_model(PO_MODEL, api_key=OPENROUTER_API_KEY)),
                PO_MAX_REFINEMENTS,
                checkpointer=checkpointer,
            )
            stories = UserStories(backlogs, LangGraphStoryWorkflow(graph), MockJiraStoryTracker(PO_MOCK_JIRA_PATH))
            run = converse(stories, start(stories, args))
            print(f"\nBacklog {run.step.backlog_id}:")
            print(run.step.summary)
    except BacklogNotFound as error:
        sys.exit(f"{error}.{memory_hint()}")
    except StoryRunFailed as error:
        cause = f": {error.__cause__}" if error.__cause__ else ""
        sys.exit(f"{error}{cause}\nContinue it with: resume --run {error.run_id}{memory_hint()}")
    except StoryNotFound as error:
        sys.exit(str(error))
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to Postgres: {error}Is the database running (docker compose up -d)?")


def memory_hint():
    if CHECKPOINT_BACKEND == "memory":
        return " (with CHECKPOINT_BACKEND=memory everything is lost when the program ends)"
    return ""


if __name__ == "__main__":
    main()
