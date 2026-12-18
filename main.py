import argparse
import sys
import threading

import psycopg
import uvicorn

from agent_flow.config import (
    CHECKPOINT_BACKEND,
    CLASSIFIER_MODEL,
    DEVELOPER_MAX_QUESTIONS,
    DEVELOPMENT_MAX_ITERATIONS,
    GITHUB_PAT,
    JIRA_API_TOKEN,
    JIRA_PROJECT_KEY,
    JIRA_SITE,
    JIRA_STORY_POINTS_FIELD,
    OPENCODE_MODEL,
    PLANNING_DEVELOPER_MAX_QUESTIONS,
    PLANNING_MAX_ITERATIONS,
    PO_MAX_QUESTIONS,
    PO_MAX_REFINEMENTS,
    PO_MODEL,
    POSTGRES_URI,
    REASONING_EFFORT,
    REPO_PREPARATION_MAX_ITERATIONS,
    WORKDIR,
    ZAI_API_KEY,
)
from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.survey import InvalidQuestionnaire
from agent_flow.infrastructure.agents.developer.opencode.developer import OpenCodeDeveloper
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.chat_model.zai import ZaiChatModel, build_zai_model
from agent_flow.infrastructure.code_host.github_mcp import READ_TIMEOUT, GithubMcpPullRequests
from agent_flow.infrastructure.connections import CHECK_TIMEOUT
from agent_flow.infrastructure.connections.github_mcp import GithubMcpConnection
from agent_flow.infrastructure.connections.jira_mcp import JiraMcpConnection
from agent_flow.infrastructure.documents.pdf import PdfDocumentReader
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import build_implementation_graph
from agent_flow.infrastructure.orchestration.langgraph.checkpointer import open_checkpointer
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.interrupts import ask_human
from agent_flow.infrastructure.orchestration.langgraph.planning_workflow import LangGraphPlanningWorkflow
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import build_development_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning import build_planning_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import build_repo_preparation_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import build_user_stories_graph
from agent_flow.infrastructure.platform.machine_id import machine_id
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.infrastructure.repository.postgres.backlog import PostgresBacklogRepository
from agent_flow.infrastructure.repository.postgres.development_history import PostgresDevelopmentHistory
from agent_flow.infrastructure.repository.postgres.sprint import PostgresSprintRepository
from agent_flow.infrastructure.repository.postgres.survey import PostgresSurveyRepository
from agent_flow.infrastructure.repository.postgres.task import PostgresTaskRepository
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient, JiraMcpProductBacklog, JiraMcpTaskTracker
from agent_flow.infrastructure.survey.json_questionnaires import QUESTIONNAIRES_FILE, JsonQuestionnaires
from agent_flow.infrastructure.workdir.git import GitWorkdir
from agent_flow.interfaces.cli import development as development_cli
from agent_flow.interfaces.cli import planning as planning_cli
from agent_flow.interfaces.api.app import create_app

API_HOST = "127.0.0.1"
API_PORT = 8000
# Ctrl+C waits for open requests; an events stream stays open while a step runs, so it is cut after this.
API_SHUTDOWN_SECONDS = 2


def build_developer(on_event=None):
    return OpenCodeDeveloper(
        WORKDIR,
        model=OPENCODE_MODEL,
        zai_api_key=ZAI_API_KEY,
        jira_api_token=JIRA_API_TOKEN,
        jira_site=JIRA_SITE,
        jira_project_key=JIRA_PROJECT_KEY,
        on_event=on_event,
    )


def build_classifier():
    return ZaiChatModel(CLASSIFIER_MODEL, api_key=ZAI_API_KEY, reasoning_effort=REASONING_EFFORT)


def build_jira(timeout=None):
    return JiraMcpClient(JIRA_SITE, JIRA_API_TOKEN, timeout=timeout)


def build_connections():
    jira = JiraMcpConnection(build_jira(timeout=CHECK_TIMEOUT), JIRA_PROJECT_KEY)
    return Connections([jira, GithubMcpConnection(GITHUB_PAT)])


def build_product_owner():
    model = build_zai_model(PO_MODEL, api_key=ZAI_API_KEY, reasoning_effort=REASONING_EFFORT)
    return LangChainProductOwner(
        model, ask=ask_human, max_questions=PO_MAX_QUESTIONS, jira=build_jira(), project_key=JIRA_PROJECT_KEY
    )


def build_graph(checkpointer, workdir, history):
    developer = build_developer(on_event=history.add_agent_event)
    classifier = build_classifier()
    return build_implementation_graph(
        repo_preparation_graph=build_repo_preparation_graph(
            developer, classifier, workdir, REPO_PREPARATION_MAX_ITERATIONS
        ),
        development_graph=build_development_graph(
            developer,
            classifier,
            DEVELOPMENT_MAX_ITERATIONS,
            max_questions=DEVELOPER_MAX_QUESTIONS,
            pull_requests=GithubMcpPullRequests(GITHUB_PAT),
            tracker=JiraMcpTaskTracker(build_jira(timeout=READ_TIMEOUT)),
            workdir=workdir,
        ),
        checkpointer=checkpointer,
    )


def open_task_repository():
    if CHECKPOINT_BACKEND == "postgres":
        tasks = PostgresTaskRepository(POSTGRES_URI)
        tasks.setup()
        return tasks
    return MemoryTaskRepository()


def open_development_history():
    if CHECKPOINT_BACKEND == "postgres":
        history = PostgresDevelopmentHistory(POSTGRES_URI)
        history.setup()
        return history
    return MemoryDevelopmentHistory()


def open_sprint_repository():
    if CHECKPOINT_BACKEND == "postgres":
        sprints = PostgresSprintRepository(POSTGRES_URI)
        sprints.setup()
        return sprints
    return MemorySprintRepository()


def open_backlog_repository():
    if CHECKPOINT_BACKEND == "postgres":
        backlogs = PostgresBacklogRepository(POSTGRES_URI)
        backlogs.setup()
        return backlogs
    return MemoryBacklogRepository()


def open_survey_repository():
    if CHECKPOINT_BACKEND == "postgres":
        responses = PostgresSurveyRepository(POSTGRES_URI)
        responses.setup()
        return responses
    return MemorySurveyRepository()


def open_questionnaires(path=QUESTIONNAIRES_FILE):
    try:
        return JsonQuestionnaires(path)
    except InvalidQuestionnaire as error:
        sys.exit(f"The survey questionnaires are not valid: {error}")


def run_in_thread(job):
    """Daemon thread: closing the program cuts the step, and the next start marks it as stopped."""
    threading.Thread(target=job, daemon=True).start()


def run_now(job):
    job()


def build_task_development(tasks, sprints, workflow, history, run_in_background):
    task_development = TaskDevelopment(tasks, sprints, workflow, history, machine_id(), run_in_background)
    task_development.recover()
    return task_development


def build_user_stories(checkpointer, run_in_background, backlogs):
    graph = build_user_stories_graph(build_product_owner(), PO_MAX_REFINEMENTS, checkpointer=checkpointer)
    user_stories = UserStories(backlogs, LangGraphStoryWorkflow(graph), machine_id(), run_in_background)
    user_stories.recover()
    return user_stories


def build_planning_workflow(checkpointer):
    graph = build_planning_graph(
        build_product_owner(),
        build_developer(),
        build_classifier(),
        PLANNING_MAX_ITERATIONS,
        checkpointer=checkpointer,
        max_questions=PLANNING_DEVELOPER_MAX_QUESTIONS,
    )
    return LangGraphPlanningWorkflow(graph)


def build_sprint_planning(sprints, tasks, workflow, run_in_background, backlogs):
    product_backlog = JiraMcpProductBacklog(build_jira(), JIRA_PROJECT_KEY, JIRA_STORY_POINTS_FIELD)
    sprint_planning = SprintPlanning(
        sprints, tasks, product_backlog, backlogs, workflow, machine_id(), run_in_background
    )
    sprint_planning.recover()
    return sprint_planning


def check_config(workdir, mode):
    if not WORKDIR:
        sys.exit("WORKDIR is not set in .env.")
    if not workdir.is_empty() and not workdir.is_repository_root():
        sys.exit(f"WORKDIR ({WORKDIR}) must be an empty folder or a clone of the project's repository.")
    if CHECKPOINT_BACKEND == "postgres" and not POSTGRES_URI:
        sys.exit("POSTGRES_URI is not set in .env.")
    if mode in ("planning", "api"):
        jira_settings = {
            "JIRA_API_TOKEN": JIRA_API_TOKEN,
            "JIRA_SITE": JIRA_SITE,
            "JIRA_PROJECT_KEY": JIRA_PROJECT_KEY,
        }
        missing = [name for name, value in jira_settings.items() if not value]
        if missing:
            sys.exit("The user stories and the sprint planning use Jira: set " + ", ".join(missing) + " in .env.")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Scrum multi-agent.")
    parser.add_argument(
        "mode",
        choices=["cli", "api", "planning"],
        help="cli: develop a task in the terminal; api: start the HTTP server; planning: plan the next sprint in the terminal",
    )
    parser.add_argument("options", nargs=argparse.REMAINDER, help="options of the chosen mode (see: main.py cli --help)")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    workdir = GitWorkdir(WORKDIR)
    check_config(workdir, args.mode)
    # Checked before anything starts, so a broken file stops the API right away.
    questionnaires = open_questionnaires() if args.mode == "api" else None

    try:
        with open_checkpointer(CHECKPOINT_BACKEND, POSTGRES_URI) as checkpointer:
            backlogs = open_backlog_repository()
            if args.mode == "planning":
                sprint_planning = build_sprint_planning(
                    open_sprint_repository(), open_task_repository(), build_planning_workflow(checkpointer), run_now, backlogs
                )
                planning_cli.run(sprint_planning, args.options)
                return
            history = open_development_history()
            tasks = open_task_repository()
            sprints = open_sprint_repository()
            development_workflow = LangGraphDevelopmentWorkflow(build_graph(checkpointer, workdir, history))
            if args.mode == "api":
                planning_workflow = build_planning_workflow(checkpointer)
                # The surveys look up sessions in the same repositories as the flows: in memory, they are the only copy.
                surveys = Surveys(questionnaires, open_survey_repository(), tasks, sprints, backlogs, machine_id())
                app = create_app(
                    task_development=build_task_development(tasks, sprints, development_workflow, history, run_in_thread),
                    user_stories=build_user_stories(checkpointer, run_in_thread, backlogs),
                    sprint_planning=build_sprint_planning(sprints, tasks, planning_workflow, run_in_thread, backlogs),
                    sprint_burndown=SprintBurndown(sprints, planning_workflow, tasks, development_workflow),
                    surveys=surveys,
                    connections=build_connections(),
                    document_reader=PdfDocumentReader(),
                )
                uvicorn.run(app, host=API_HOST, port=API_PORT, timeout_graceful_shutdown=API_SHUTDOWN_SECONDS)
            else:
                development_cli.run(
                    build_task_development(tasks, sprints, development_workflow, history, run_now), args.options
                )
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to Postgres: {error}Is the database running (docker compose up -d)?")


if __name__ == "__main__":
    main()
