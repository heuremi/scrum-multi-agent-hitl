import argparse
import sys
import threading
from contextlib import nullcontext

import psycopg
import uvicorn
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.config import (
    CHECKPOINT_BACKEND,
    CLASSIFIER_MODEL,
    DEVELOPMENT_MAX_ITERATIONS,
    JIRA_API_TOKEN,
    JIRA_EMAIL,
    OPENCODE_MODEL,
    OPENROUTER_API_KEY,
    POSTGRES_URI,
    REPO_PREPARATION_MAX_ITERATIONS,
    WORKDIR,
)
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.infrastructure.agents.developer.opencode.developer import OpenCodeDeveloper
from agent_flow.infrastructure.chat_model.openrouter import OpenRouterChatModel
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import (
    build_implementation_graph,
    initial_implementation_state,
)
from agent_flow.infrastructure.orchestration.langgraph.checkpointer import open_postgres_checkpointer
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.session_service import LangGraphSessionService
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import build_development_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import build_repo_preparation_graph
from agent_flow.infrastructure.platform.machine_id import machine_id
from agent_flow.infrastructure.task_repository.memory import MemoryTaskRepository
from agent_flow.infrastructure.task_repository.postgres import PostgresTaskRepository
from agent_flow.infrastructure.workdir.git import GitWorkdir
from agent_flow.interfaces import cli
from agent_flow.interfaces.api.app import create_app

API_HOST = "127.0.0.1"
API_PORT = 8000


def open_checkpointer():
    if CHECKPOINT_BACKEND == "memory":
        return nullcontext(InMemorySaver())
    if CHECKPOINT_BACKEND == "postgres":
        return open_postgres_checkpointer(POSTGRES_URI)
    raise ValueError(f"Unknown checkpoint backend: {CHECKPOINT_BACKEND!r}")


def build_graph(checkpointer, workdir):
    developer = OpenCodeDeveloper(WORKDIR, model=OPENCODE_MODEL, jira_email=JIRA_EMAIL, jira_api_token=JIRA_API_TOKEN)
    classifier = OpenRouterChatModel(CLASSIFIER_MODEL, api_key=OPENROUTER_API_KEY)
    return build_implementation_graph(
        repo_preparation_graph=build_repo_preparation_graph(
            developer, classifier, workdir, REPO_PREPARATION_MAX_ITERATIONS
        ),
        development_graph=build_development_graph(developer, classifier, DEVELOPMENT_MAX_ITERATIONS),
        checkpointer=checkpointer,
    )


def open_task_repository():
    if CHECKPOINT_BACKEND == "postgres":
        tasks = PostgresTaskRepository(POSTGRES_URI)
        tasks.setup()
        return tasks
    return MemoryTaskRepository()


def run_in_thread(job):
    """Daemon thread: closing the program cuts the step, and the next start marks it as stopped."""
    threading.Thread(target=job, daemon=True).start()


def build_task_development(graph):
    task_development = TaskDevelopment(open_task_repository(), LangGraphDevelopmentWorkflow(graph), machine_id(), run_in_thread)
    task_development.recover()
    return task_development


def check_config(workdir):
    if not WORKDIR:
        sys.exit("WORKDIR is not set in .env.")
    if not workdir.is_empty() and not workdir.is_repository_root():
        sys.exit(f"WORKDIR ({WORKDIR}) must be an empty folder or a clone of the project's repository.")
    if CHECKPOINT_BACKEND == "postgres" and not POSTGRES_URI:
        sys.exit("POSTGRES_URI is not set in .env.")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Scrum multi-agent.")
    parser.add_argument("mode", choices=["cli", "api"], help="cli: run in the terminal; api: start the HTTP server")
    parser.add_argument("options", nargs=argparse.REMAINDER, help="options of the chosen mode (see: main.py cli --help)")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    workdir = GitWorkdir(WORKDIR)
    check_config(workdir)

    try:
        with open_checkpointer() as checkpointer:
            graph = build_graph(checkpointer, workdir)
            if args.mode == "api":
                uvicorn.run(create_app(task_development=build_task_development(graph)), host=API_HOST, port=API_PORT)
            else:
                cli.run(LangGraphSessionService(graph, initial_implementation_state), args.options)
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to Postgres: {error}Is the database running (docker compose up -d)?")


if __name__ == "__main__":
    main()
