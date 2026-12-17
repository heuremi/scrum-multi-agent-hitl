import argparse
import sys
from contextlib import contextmanager
from pathlib import Path

import psycopg

from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.config import (
    CHECKPOINT_BACKEND,
    JIRA_API_TOKEN,
    JIRA_PROJECT_KEY,
    JIRA_SITE,
    PO_MAX_QUESTIONS,
    PO_MAX_REFINEMENTS,
    PO_MODEL,
    POSTGRES_URI,
    REASONING_EFFORT,
    ZAI_API_KEY,
)
from agent_flow.domain.backlog import Backlog, BacklogExists, NoBacklog, NoKickoff, NoRun, RunInProgress, StoryNotFound
from agent_flow.domain.question import Answer, Question, answer_problem
from agent_flow.domain.story import format_story
from agent_flow.domain.story_run import NotRunOwner, RunStatus, StoriesAlreadySaved, StoryRun, WrongRunStatus
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.chat_model.zai import build_zai_model
from agent_flow.infrastructure.orchestration.langgraph.checkpointer import open_checkpointer
from agent_flow.infrastructure.orchestration.langgraph.interrupts import ask_human
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import build_user_stories_graph
from agent_flow.infrastructure.platform.machine_id import machine_id
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.postgres.backlog import PostgresBacklogRepository
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the Product Owner flows (for testing).")
    flows = parser.add_subparsers(dest="flow", required=True)

    generate = flows.add_parser("generate", help="write the stories of the backlog (only once, unless it was abandoned)")
    generate.add_argument("--context", required=True, help="path to the context document")
    generate.add_argument("--instruction", required=True, help="what the student asks for")

    add = flows.add_parser("add", help="add one story to the backlog")
    add.add_argument("--request", required=True, help="the story that is missing")

    refine = flows.add_parser("refine", help="refine one story of the backlog")
    refine.add_argument("--story", required=True, help="the story id, for example US-2")
    refine.add_argument("--feedback", required=True, help="what to change")

    for name, help_text in [
        ("resume", "continue the run that was cut"),
        ("abandon", "close the open run without saving it"),
        ("show", "show the stories of the backlog"),
    ]:
        flows.add_parser(name, help=help_text)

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


def check_jira():
    settings = {"JIRA_API_TOKEN": JIRA_API_TOKEN, "JIRA_SITE": JIRA_SITE, "JIRA_PROJECT_KEY": JIRA_PROJECT_KEY}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        sys.exit("The Product Owner publishes the approved stories in Jira: set " + ", ".join(missing) + " in .env.")


def build_user_stories(backlogs, checkpointer) -> UserStories:
    model = build_zai_model(PO_MODEL, api_key=ZAI_API_KEY, reasoning_effort=REASONING_EFFORT)
    jira = JiraMcpClient(JIRA_SITE, JIRA_API_TOKEN)
    product_owner = LangChainProductOwner(
        model, ask=ask_human, max_questions=PO_MAX_QUESTIONS, jira=jira, project_key=JIRA_PROJECT_KEY
    )
    graph = build_user_stories_graph(product_owner, PO_MAX_REFINEMENTS, checkpointer=checkpointer)
    stories = UserStories(backlogs, LangGraphStoryWorkflow(graph), machine_id(), run_now)
    stories.recover()
    return stories


def run_now(job):
    """The terminal waits for each step, so it runs in the foreground."""
    job()


def start(stories: UserStories, args) -> StoryRun:
    if args.flow == "generate":
        return stories.generate(args.instruction, Path(args.context).read_text(encoding="utf-8"))
    if args.flow == "add":
        return stories.add(args.request)
    if args.flow == "refine":
        return stories.refine(args.story, args.feedback)
    run = stories.current_run()
    if run.status == RunStatus.WAITING:
        return run
    return stories.retry()


def converse(stories: UserStories, ask=input) -> StoryRun:
    """Show each question and pass the human's reply until the run ends: finished, or stopped by an error."""
    run = stories.current_run()
    while run.status == RunStatus.WAITING:
        print(run.question)
        if run.questions:
            stories.answer([answer_question(question, ask) for question in run.questions])
        else:
            stories.answer(ask("\nYour reply: "))
        run = stories.current_run()
    return run


def answer_question(question: Question, ask=input) -> Answer:
    """Show the question with its options, another answer and "I don't know", and ask until the choice fits it."""
    options = question["options"]
    other, unknown = len(options) + 1, len(options) + 2
    print(f"\n[{question['header']}] {question['question']}")
    for number, option in enumerate(options, start=1):
        print(f"  {number}. {option['label']}: {option['description']}")
    print(f"  {other}. Another answer\n  {unknown}. I don't know")
    how = "the numbers, separated by commas" if question["multi_select"] else "a number"
    while True:
        numbers = [int(part) for part in ask(f"Choose {how}: ").replace(",", " ").split() if part.isdigit()]
        if not numbers or not all(1 <= number <= unknown for number in numbers):
            print(f"Choose between 1 and {unknown}.")
            continue
        answer: Answer = {
            "selected": [options[number - 1]["label"] for number in numbers if number < other],
            "other": ask("Your answer: ") if other in numbers else "",
            "unknown": unknown in numbers,
        }
        problem = answer_problem(question, answer)
        if problem is None:
            return answer
        print(problem)


def report(run: StoryRun) -> None:
    """Print the summary of a finished run, or exit saying how to continue a stopped one."""
    if run.status == RunStatus.STOPPED:
        sys.exit(f"The run stopped before it ended (see the error above). Continue it with: resume{memory_hint()}")
    print(f"\n{run.summary}")


def show(backlog: Backlog):
    print(f"Backlog: {backlog.instruction}")
    if backlog.product_goal:
        print(f"Product goal: {backlog.product_goal}")
    for story in backlog.stories:
        print(f"\n--- {story['status']} {story['tracker_key']}".rstrip())
        print(format_story(story))


def main(argv=None):
    args = parse_args(argv)
    check_jira()
    try:
        with open_backends() as (backlogs, checkpointer):
            stories = build_user_stories(backlogs, checkpointer)
            if args.flow == "show":
                show(stories.backlog())
                return
            if args.flow == "abandon":
                stories.abandon()
                print("The run was abandoned.")
                return
            try:
                start(stories, args)
                run = converse(stories)
            except (KeyboardInterrupt, EOFError):
                sys.exit(f"\nStopped. Continue it with: resume{memory_hint()}")
            report(run)
    except NoBacklog as error:
        sys.exit(f"{error}.{memory_hint()}")
    except (
        BacklogExists, NoKickoff, StoryNotFound, NoRun, RunInProgress, WrongRunStatus, NotRunOwner, StoriesAlreadySaved
    ) as error:
        sys.exit(str(error))
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to Postgres: {error}Is the database running (docker compose up -d)?")


def memory_hint():
    if CHECKPOINT_BACKEND == "memory":
        return " (with CHECKPOINT_BACKEND=memory everything is lost when the program ends)"
    return ""


if __name__ == "__main__":
    main()
