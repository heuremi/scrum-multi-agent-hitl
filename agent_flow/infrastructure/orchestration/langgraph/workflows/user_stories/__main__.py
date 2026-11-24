import argparse
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg

from agent_flow.application.use_cases.user_stories import StoryRunFailed, UserStories
from agent_flow.config import (
    CHECKPOINT_BACKEND,
    OPENROUTER_API_KEY,
    PO_MAX_REFINEMENTS,
    PO_MOCK_JIRA_PATH,
    PO_MODEL,
    POSTGRES_URI,
)
from agent_flow.domain.backlog import Backlog, BacklogNotFound, NoRun, RunInProgress, StoryNotFound
from agent_flow.domain.story import format_story
from agent_flow.domain.story_run import RunStatus, StoryRun, WrongRunStatus
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from agent_flow.infrastructure.backlog_repository.postgres import PostgresBacklogRepository
from agent_flow.infrastructure.chat_model.openrouter import build_openrouter_model
from agent_flow.infrastructure.orchestration.langgraph.checkpointer import open_checkpointer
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

    for name, help_text in [
        ("resume", "continue the run of a backlog that was cut"),
        ("abandon", "close the open run of a backlog without saving it"),
        ("show", "show the stories of a backlog"),
    ]:
        flows.add_parser(name, help=help_text).add_argument("--backlog", required=True, help="the backlog id")

    return parser.parse_args(argv)


@contextmanager
def open_backends():
    """The backlog repository and the checkpointer: in memory, or in Postgres to keep them between runs."""
    if CHECKPOINT_BACKEND == "postgres":
        if not POSTGRES_URI:
            sys.exit("POSTGRES_URI is not set in .env.")
        backlogs = PostgresBacklogRepository(POSTGRES_URI)
        backlogs.setup()
    else:
        backlogs = MemoryBacklogRepository()
    with open_checkpointer(CHECKPOINT_BACKEND, POSTGRES_URI) as checkpointer:
        yield backlogs, checkpointer


def build_user_stories(backlogs, checkpointer) -> UserStories:
    graph = build_user_stories_graph(
        LangChainProductOwner(build_openrouter_model(PO_MODEL, api_key=OPENROUTER_API_KEY)),
        PO_MAX_REFINEMENTS,
        checkpointer=checkpointer,
    )
    return UserStories(backlogs, LangGraphStoryWorkflow(graph), MockJiraStoryTracker(PO_MOCK_JIRA_PATH))


def start(stories: UserStories, args) -> StoryRun:
    if args.flow == "generate":
        return stories.generate(args.instruction, Path(args.context).read_text(encoding="utf-8"))
    if args.flow == "add":
        return stories.add(args.backlog, args.request)
    if args.flow == "refine":
        return stories.refine(args.backlog, args.story, args.feedback)
    return stories.resume(args.backlog)


def converse(stories: UserStories, run: StoryRun, ask=input) -> StoryRun:
    """Show each question and pass the human's reply until the run finishes."""
    while run.status == RunStatus.WAITING:
        print(run.question)
        run = stories.answer(run.backlog_id, ask("\nYour reply: "))
    return run


def show(backlog: Backlog):
    print(f"Backlog {backlog.id}: {backlog.instruction}")
    for story in backlog.stories:
        print(f"\n--- {story['status']} {story['tracker_key']}".rstrip())
        print(format_story(story))


def main(argv=None):
    args = parse_args(argv)
    try:
        with open_backends() as (backlogs, checkpointer):
            stories = build_user_stories(backlogs, checkpointer)
            if args.flow == "show":
                show(stories.backlog(args.backlog))
                return
            if args.flow == "abandon":
                stories.abandon(args.backlog)
                print(f"The run of backlog {args.backlog} was abandoned.")
                return
            run = start(stories, args)
            print(f"Backlog {run.backlog_id}\n")
            try:
                run = converse(stories, run)
            except (KeyboardInterrupt, EOFError):
                sys.exit(f"\nStopped. Continue it with: resume --backlog {run.backlog_id}{memory_hint()}")
            print(f"\n{run.summary}")
    except StoryRunFailed as error:
        sys.exit(f"{error}: {error.__cause__}\nContinue it with: resume --backlog {error.backlog_id}{memory_hint()}")
    except BacklogNotFound as error:
        sys.exit(f"{error}.{memory_hint()}")
    except (StoryNotFound, NoRun, RunInProgress, WrongRunStatus) as error:
        sys.exit(str(error))
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to Postgres: {error}Is the database running (docker compose up -d)?")


def memory_hint():
    if CHECKPOINT_BACKEND == "memory":
        return " (with CHECKPOINT_BACKEND=memory everything is lost when the program ends)"
    return ""


if __name__ == "__main__":
    main()
