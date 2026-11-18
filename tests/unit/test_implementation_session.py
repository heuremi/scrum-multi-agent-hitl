import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import FINISHED, NOT_FOUND, WAITING
from agent_flow.application.use_cases.sessions import start_session
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.task import InvalidIssueKeyError
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import (
    build_implementation_graph,
    initial_implementation_state,
)
from agent_flow.infrastructure.orchestration.langgraph.session_service import LangGraphSessionService
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import build_development_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import build_repo_preparation_graph
from tests.fakes import FakeChatModel, FakeDeveloper, FakeWorkdir


def build_service():
    developer = FakeDeveloper()
    classifier = FakeChatModel(default="CHANGES")
    workdir = FakeWorkdir(branch="feature/SCRUM-1")
    graph = build_implementation_graph(
        repo_preparation_graph=build_repo_preparation_graph(developer, classifier, workdir, 3),
        development_graph=build_development_graph(developer, classifier, 3),
        checkpointer=InMemorySaver(),
    )
    return LangGraphSessionService(graph, initial_implementation_state)


def test_session_runs_repo_preparation_then_development():
    service = build_service()

    status = start_session(service, " scrum-1 ")
    questions = []
    while status.state == WAITING:
        questions.append(status.question)
        status = service.resume(status.thread_id, "yes")

    assert len(questions) == 3  # branch, plan and code reviews
    assert status.state == FINISHED
    assert status.outcome == COMPLETED
    records = service.records(status.thread_id)
    assert len(records) == 5
    assert {record["workflow"] for record in records} == {"development"}


def test_invalid_issue_key_is_rejected():
    with pytest.raises(InvalidIssueKeyError):
        start_session(build_service(), "not a key")


def test_unknown_session_is_not_found():
    assert build_service().status("missing").state == NOT_FOUND
