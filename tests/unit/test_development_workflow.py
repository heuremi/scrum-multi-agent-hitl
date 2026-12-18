from unittest.mock import ANY

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import Finished, WaitingForAnswer
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.development import Stage
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import build_implementation_graph
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import build_development_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.prompts import DEVELOPER_ASKS
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import build_repo_preparation_graph
from tests.fakes import (
    PULL_REQUEST,
    FakeChatModel,
    FakeDeveloper,
    FakePullRequests,
    FakeTaskTracker,
    FakeWorkdir,
    merged_pull_request,
)

LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
GO = {"selected": ["Go"], "other": "", "unknown": False}
ASKS = AgentResult(True, "", session="s", pending_questions=[LANGUAGE])


def build_workflow(developer=None, max_questions=0, pull_requests=None):
    developer = developer or FakeDeveloper()
    classifier = FakeChatModel(default="CHANGES")
    workdir = FakeWorkdir(branch="feature/SCRUM-1")
    graph = build_implementation_graph(
        repo_preparation_graph=build_repo_preparation_graph(developer, classifier, workdir, 3),
        development_graph=build_development_graph(
            developer,
            classifier,
            3,
            max_questions=max_questions,
            pull_requests=pull_requests or FakePullRequests(),
            tracker=FakeTaskTracker(),
            workdir=workdir,
            settle_seconds=0,
        ),
        checkpointer=InMemorySaver(),
    )
    return LangGraphDevelopmentWorkflow(graph)


def ignore(stage):
    pass


def test_a_development_runs_step_by_step_until_it_finishes():
    workflow = build_workflow()

    results = [workflow.start("d1", "SCRUM-1", ignore)]
    while isinstance(results[-1], WaitingForAnswer):
        results.append(workflow.answer("d1", "yes", ignore))

    assert len(results) == 5  # branch, plan and code reviews, the pull request review, then the end
    assert isinstance(results[-1], Finished)
    assert results[-1].outcome == COMPLETED
    records = workflow.records("d1")
    steps = [(record["workflow"], record.get("action") or record.get("stage") or record["kind"]) for record in records]
    assert steps == [
        ("repo_preparation", "prepare_repo"),
        ("development", "plan"),
        ("development", "plan"),
        ("development", "code"),
        ("development", "code"),
        ("development", "commit"),
        ("development", "pull_request_check"),
        ("development", "move_to_done"),
    ]


def test_each_stage_is_reported_before_the_developer_works_in_it():
    developer = FakeDeveloper()
    workflow = build_workflow(developer)
    timeline = developer.calls  # the stages go in the same list as the developer's calls

    result = workflow.start("d1", "SCRUM-1", timeline.append)
    while isinstance(result, WaitingForAnswer):
        result = workflow.answer("d1", "yes", timeline.append)

    assert [item if isinstance(item, Stage) else item[0] for item in timeline] == [
        Stage.PREPARE_REPO, "prepare_repo",
        Stage.PREPARE_REPO,  # answering the branch question runs the repository node again
        Stage.PLAN, "plan",
        Stage.CODE, "code",
        "commit",
        Stage.PULL_REQUEST_REVIEW,
        Stage.PULL_REQUEST_REVIEW,  # answering the review question runs the pause again
        "move_to_done",
    ]


def test_asking_for_changes_runs_the_planner_again():
    developer = FakeDeveloper()
    workflow = build_workflow(developer)
    workflow.start("d1", "SCRUM-1", ignore)
    workflow.answer("d1", "yes", ignore)  # branch

    result = workflow.answer("d1", "split it into two functions", ignore)  # plan

    assert isinstance(result, WaitingForAnswer)
    plans = [call for call in developer.calls if call[0] == "plan"]
    assert plans[-1][2] == "split it into two functions"


def test_retry_repeats_the_step_that_failed():
    workflow = build_workflow(FakeDeveloper(fail_once="plan"))
    workflow.start("d1", "SCRUM-1", ignore)

    with pytest.raises(RuntimeError):
        workflow.answer("d1", "yes", ignore)  # branch approved, then the planner fails

    result = workflow.retry("d1", ignore)

    assert isinstance(result, WaitingForAnswer)
    assert "plan" in result.question.lower()


def test_retrying_a_failed_check_runs_only_the_check():
    developer = FakeDeveloper()
    pull_requests = FakePullRequests([RuntimeError("read failed"), merged_pull_request()])
    workflow = build_workflow(developer, pull_requests=pull_requests)
    workflow.start("d1", "SCRUM-1", ignore)
    for _ in range(3):  # branch, plan, code
        workflow.answer("d1", "yes", ignore)
    with pytest.raises(RuntimeError, match="read failed"):
        workflow.answer("d1", "reviewed", ignore)

    result = workflow.retry("d1", ignore)

    assert result == Finished(outcome=COMPLETED, summary=ANY)
    assert [call[0] for call in developer.calls].count("commit") == 1 and len(pull_requests.reads) == 2


def test_the_pull_request_address_is_known_once_it_is_opened():
    workflow = build_workflow()
    workflow.start("d1", "SCRUM-1", ignore)
    opened = []
    for reply in ["yes", "yes", "yes", "reviewed"]:  # branch, plan, code, then the pull request review
        opened.append(workflow.pull_request("d1"))
        workflow.answer("d1", reply, ignore)
    opened.append(workflow.pull_request("d1"))

    assert opened == [None, None, None, PULL_REQUEST, PULL_REQUEST]  # waiting for its review, then finished


def test_two_developments_do_not_mix():
    workflow = build_workflow()
    workflow.start("d1", "SCRUM-1", ignore)
    workflow.start("d2", "SCRUM-2", ignore)

    workflow.answer("d1", "yes", ignore)

    assert workflow.graph.get_state({"configurable": {"thread_id": "d2"}}).values["task"] == "SCRUM-2"
    assert workflow.graph.get_state({"configurable": {"thread_id": "d1"}}).values["task"] == "SCRUM-1"


def test_the_developer_questions_wait_for_one_answer_each_through_the_subgraph():
    workflow = build_workflow(FakeDeveloper(plan=[ASKS, "The plan."]), max_questions=4)
    workflow.start("d1", "SCRUM-1", ignore)  # waits on the branch review

    result = workflow.answer("d1", "yes", ignore)  # the branch is OK, so the plan runs and asks

    assert result == WaitingForAnswer(DEVELOPER_ASKS, [LANGUAGE])
    result = workflow.answer("d1", [PYTHON], ignore)
    assert result.questions == [] and "The plan." in result.question


def test_two_developer_pauses_are_answered_by_id_through_the_subgraph():
    developer = FakeDeveloper(plan=[ASKS, ASKS, "The plan."])
    workflow = build_workflow(developer, max_questions=4)
    workflow.start("d1", "SCRUM-1", ignore)
    first = workflow.answer("d1", "yes", ignore)  # the branch is OK, so the plan runs and asks

    second = workflow.answer("d1", [PYTHON], ignore)
    result = workflow.answer("d1", [GO], ignore)

    assert first == second == WaitingForAnswer(DEVELOPER_ASKS, [LANGUAGE])
    assert result.questions == [] and "The plan." in result.question
    plans = [(session, [item["answer"] for item in answers], left) for _, session, answers, left in developer.continued]
    assert plans == [(None, [], 4), ("s", ["Python"], 3), ("s", ["Go"], 2)]
