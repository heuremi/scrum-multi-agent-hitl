import json
from datetime import date

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import Finished, PublishedSprint, WaitingForAnswer
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.infrastructure.orchestration.langgraph.planning_workflow import LangGraphPlanningWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning import build_planning_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.nodes import AgentFailed
from tests.fakes import FakeChatModel, FakeDeveloper, FakeProductOwner

BACKLOG = [{"key": "SCRUM-1", "summary": "Log in", "description": "", "story_points": None}]
SPRINT = ("Sprint 1", date(2026, 11, 24), date(2026, 12, 8))
GOAL = "Users can log in."
SELECTION = "```json\n" + json.dumps({"story_points": {"SCRUM-1": 3}, "selected": ["SCRUM-1"]}) + "\n```"
TASKS = "```json\n" + json.dumps(
    {"tasks": [{"summary": "Form", "description": "", "acceptance_criteria": ["Shows fields"], "hours": 4}]}
) + "\n```"
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = AgentResult(True, "", session="s", pending_questions=[LANGUAGE])


def build_workflow(developer, max_questions=0):
    graph = build_planning_graph(
        FakeProductOwner(goals=[GOAL], candidates=[["SCRUM-1"]]),
        developer,
        FakeChatModel(default="CHANGES"),
        3,
        checkpointer=InMemorySaver(),
        max_questions=max_questions,
    )
    return LangGraphPlanningWorkflow(graph)


def test_a_planning_runs_step_by_step_and_gives_what_the_developer_published():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[TASKS])
    workflow = build_workflow(developer)

    results = [workflow.start("p1", BACKLOG, 5, *SPRINT, "")]
    assert workflow.publication("p1") is None
    while isinstance(results[-1], WaitingForAnswer):
        results.append(workflow.answer("p1", "yes"))

    assert len(results) == 5  # goal, candidates, selection and tasks reviews, then the end
    assert isinstance(results[-1], Finished) and results[-1].outcome == COMPLETED
    assert workflow.publication("p1") == PublishedSprint("42", {"SCRUM-1": ["TASK-1"]}, *SPRINT[1:])
    assert developer.calls[-1][:4] == ("publish_sprint", *SPRINT)
    assert len(workflow.records("p1")) == 14  # each agent call adds its agent run and its proposal


def test_retry_repeats_a_step_that_failed():
    failed = AgentResult(success=False, output="OpenCode was not found in PATH.")
    workflow = build_workflow(FakeDeveloper(estimates=[failed, SELECTION], breakdowns=[TASKS]))
    workflow.start("p1", BACKLOG, 5, *SPRINT, "")
    workflow.answer("p1", "yes")  # the goal

    with pytest.raises(AgentFailed):
        workflow.answer("p1", "yes")  # the candidates, then the estimate fails

    result = workflow.retry("p1")

    assert isinstance(result, WaitingForAnswer)
    assert result.question.startswith("The Developer gave story points")


def test_retry_repeats_a_break_down_that_failed():
    failed = AgentResult(success=False, output="OpenCode was not found in PATH.")
    workflow = build_workflow(FakeDeveloper(estimates=[SELECTION], breakdowns=[failed, TASKS]))
    workflow.start("p1", BACKLOG, 5, *SPRINT, "")
    workflow.answer("p1", "yes")  # the goal
    workflow.answer("p1", "yes")  # the candidates

    with pytest.raises(AgentFailed):
        workflow.answer("p1", "yes")  # the selection, then the break down fails

    result = workflow.retry("p1")

    assert result.question.startswith("The Developer broke SCRUM-1")


def test_the_pause_says_the_developer_asks_to_estimate():
    workflow = build_workflow(FakeDeveloper(estimates=[ASKS, SELECTION], breakdowns=[TASKS]), max_questions=4)
    workflow.start("p1", BACKLOG, 5, *SPRINT, "")
    workflow.answer("p1", "yes")  # the goal

    result = workflow.answer("p1", "yes")  # the candidates, then the estimate asks

    assert result == WaitingForAnswer("The Developer needs your answers to estimate the candidate stories.", [LANGUAGE])
    assert workflow.answer("p1", [PYTHON]).question.startswith("The Developer gave story points")


def test_the_pause_names_the_story_the_developer_breaks_down():
    workflow = build_workflow(FakeDeveloper(estimates=[SELECTION], breakdowns=[ASKS, TASKS]), max_questions=4)
    workflow.start("p1", BACKLOG, 5, *SPRINT, "")
    for _ in range(2):
        workflow.answer("p1", "yes")  # the goal and the candidates

    result = workflow.answer("p1", "yes")  # the selection, then the break down asks

    assert result == WaitingForAnswer(
        "The Developer needs your answers to break SCRUM-1 Log in (story 1 of 1) into tasks.", [LANGUAGE]
    )
    assert workflow.answer("p1", [PYTHON]).question.startswith("The Developer broke SCRUM-1")


def test_retry_after_the_answers_repeats_only_the_continuation_with_the_same_answers():
    failed = AgentResult(False, "OpenCode failed.", session="s")
    developer = FakeDeveloper(estimates=[ASKS, failed, SELECTION], breakdowns=[TASKS])
    workflow = build_workflow(developer, max_questions=4)
    workflow.start("p1", BACKLOG, 5, *SPRINT, "")
    workflow.answer("p1", "yes")  # the goal
    workflow.answer("p1", "yes")  # the candidates, then the estimate asks
    with pytest.raises(AgentFailed):
        workflow.answer("p1", [PYTHON])  # the continuation fails

    result = workflow.retry("p1")

    assert result.question.startswith("The Developer gave story points")
    estimates = [(session, [item["answer"] for item in answers], left)
                 for step, session, answers, left in developer.continued if step == "estimate"]
    assert estimates == [(None, [], 4), ("s", ["Python"], 3), ("s", ["Python"], 3)]
