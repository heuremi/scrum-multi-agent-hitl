import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import Finished, WaitingForAnswer
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import build_implementation_graph
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import build_development_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import build_repo_preparation_graph
from tests.fakes import FakeChatModel, FakeDeveloper, FakeWorkdir


def build_workflow(developer=None):
    developer = developer or FakeDeveloper()
    classifier = FakeChatModel(default="CHANGES")
    workdir = FakeWorkdir(branch="feature/SCRUM-1")
    graph = build_implementation_graph(
        repo_preparation_graph=build_repo_preparation_graph(developer, classifier, workdir, 3),
        development_graph=build_development_graph(developer, classifier, 3),
        checkpointer=InMemorySaver(),
    )
    return LangGraphDevelopmentWorkflow(graph)


def test_a_development_runs_step_by_step_until_it_finishes():
    workflow = build_workflow()

    results = [workflow.start("d1", "SCRUM-1")]
    while isinstance(results[-1], WaitingForAnswer):
        results.append(workflow.answer("d1", "yes"))

    assert len(results) == 4  # branch, plan and code reviews, then the end
    assert isinstance(results[-1], Finished)
    assert results[-1].outcome == COMPLETED
    records = workflow.records("d1")
    assert len(records) == 5
    assert {record["workflow"] for record in records} == {"development"}


def test_asking_for_changes_runs_the_planner_again():
    developer = FakeDeveloper()
    workflow = build_workflow(developer)
    workflow.start("d1", "SCRUM-1")
    workflow.answer("d1", "yes")  # branch

    result = workflow.answer("d1", "split it into two functions")  # plan

    assert isinstance(result, WaitingForAnswer)
    plans = [call for call in developer.calls if call[0] == "plan"]
    assert plans[-1][2] == "split it into two functions"


def test_retry_repeats_the_step_that_failed():
    workflow = build_workflow(FakeDeveloper(fail_once="plan"))
    workflow.start("d1", "SCRUM-1")

    with pytest.raises(RuntimeError):
        workflow.answer("d1", "yes")  # branch approved, then the planner fails

    result = workflow.retry("d1")

    assert isinstance(result, WaitingForAnswer)
    assert "plan" in result.question.lower()


def test_two_developments_do_not_mix():
    workflow = build_workflow()
    workflow.start("d1", "SCRUM-1")
    workflow.start("d2", "SCRUM-2")

    workflow.answer("d1", "yes")

    assert workflow.graph.get_state({"configurable": {"thread_id": "d2"}}).values["task"] == "SCRUM-2"
    assert workflow.graph.get_state({"configurable": {"thread_id": "d1"}}).values["task"] == "SCRUM-1"
