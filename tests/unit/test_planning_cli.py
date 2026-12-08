from datetime import date

import pytest

from agent_flow.application.ports import PublishedSprint
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.domain.development import Status
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.cli import planning as planning_cli
from tests.fakes import FakePlanningWorkflow, FakeProductBacklog, backlogs_after_kickoff, done_tasks, finished, waiting

MACHINE = "this-machine"
BACKLOG = [{"key": "SCRUM-1", "summary": "Log in", "description": "", "story_points": None}]
PUBLISHED = PublishedSprint("sprint-1", {"SCRUM-1": ["TASK-1"]}, date(2026, 12, 2), date(2026, 12, 9))
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = "The Developer needs your answers to estimate the candidate stories."


def run_now(job):
    job()


def build(*results, backlog=BACKLOG, sprints=None, backlogs=None, tasks=None):
    records = [{"kind": "agent_proposal", "at": "now", "step": "goal"}]
    workflow = FakePlanningWorkflow(results, published=PUBLISHED, records=records)
    backlogs = backlogs or backlogs_after_kickoff()
    service = SprintPlanning(
        sprints or MemorySprintRepository(),
        tasks or MemoryTaskRepository(),
        FakeProductBacklog(backlog),
        backlogs,
        workflow,
        MACHINE,
        run_now,
    )
    return service, workflow


@pytest.fixture
def replies(monkeypatch):
    """What the human types, in order."""
    typed = []
    monkeypatch.setattr("builtins.input", lambda prompt="": typed.pop(0))
    return typed


def test_plans_a_sprint_until_it_is_published(replies, capsys):
    service, workflow = build(
        waiting("Is the goal OK?"), waiting("Are the tasks OK?"), finished(COMPLETED, "Published as sprint sprint-1.")
    )
    replies.extend(["yes", "yes"])

    planning_cli.run(service, ["--capacity", "20", "--weeks", "2"])

    out = capsys.readouterr().out
    assert "Is the goal OK?" in out and "Are the tasks OK?" in out
    assert "Outcome: completed" in out
    assert "Published as sprint sprint-1." in out
    assert "SCRUM-1: TASK-1" in out
    assert workflow.calls[0][3] == 20


def test_starting_needs_the_capacity_and_the_weeks(capsys):
    service, workflow = build()

    planning_cli.run(service, ["--capacity", "20"])

    assert "give --capacity and --weeks" in capsys.readouterr().out
    assert workflow.calls == []


def test_continues_the_open_planning_of_this_machine(replies, capsys):
    sprints = MemorySprintRepository()
    first, _ = build(waiting("Is the goal OK?"), sprints=sprints)
    first.start(capacity=20, weeks=2)
    service, workflow = build(finished(COMPLETED, "Approved."), sprints=sprints)
    replies.append("yes")

    planning_cli.run(service, [])

    out = capsys.readouterr().out
    assert "Continuing the planning of sprint 1" in out
    assert "ignored" not in out
    assert workflow.calls[0][0] == "answer"


def test_continuing_warns_that_new_capacity_and_weeks_are_ignored(replies, capsys):
    sprints = MemorySprintRepository()
    first, _ = build(waiting("Is the goal OK?"), sprints=sprints)
    first.start(capacity=20, weeks=2)
    service, workflow = build(finished(COMPLETED, "Approved."), sprints=sprints)
    replies.append("yes")

    planning_cli.run(service, ["--capacity", "8", "--weeks", "1"])

    out = capsys.readouterr().out
    assert "--capacity and --weeks are ignored: this planning started with 20 points and 2 weeks." in out
    assert "run --abandon first" in out
    assert "start" not in [call[0] for call in workflow.calls]


def test_shows_rule_errors_instead_of_failing(capsys):
    service, _ = build(backlog=[])

    planning_cli.run(service, ["--capacity", "20", "--weeks", "2"])

    assert "The product backlog has no stories to plan" in capsys.readouterr().out


def test_shows_that_the_kickoff_is_missing(capsys):
    service, _ = build(backlogs=MemoryBacklogRepository())

    planning_cli.run(service, ["--capacity", "20", "--weeks", "2"])

    assert "The kickoff is not done" in capsys.readouterr().out


def test_the_next_sprint_waits_for_the_pending_tasks(capsys):
    service, workflow = build(finished(COMPLETED, "Published as sprint sprint-1."), waiting())
    planning_cli.run(service, ["--capacity", "20", "--weeks", "2"])

    planning_cli.run(service, ["--capacity", "20", "--weeks", "2"])

    assert "Sprint 1 still has tasks to complete: TASK-1" in capsys.readouterr().out
    assert sum(call[0] == "start" for call in workflow.calls) == 1


def test_abandons_the_open_planning(capsys):
    service, _ = build(waiting())
    service.start(capacity=20, weeks=2)

    planning_cli.run(service, ["--abandon"])

    assert "The planning of sprint 1 was abandoned." in capsys.readouterr().out
    assert service.current().status == Status.ABANDONED


def test_shows_the_records_of_an_earlier_sprint(capsys):
    service, _ = build(finished(COMPLETED, "Approved."), waiting(), tasks=done_tasks("TASK-1"))
    service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)

    planning_cli.run(service, ["--metrics", "1"])

    out = capsys.readouterr().out
    assert "Sprint: 1" in out
    assert "1. agent_proposal · now" in out


def test_shows_the_records_of_a_finished_planning(capsys):
    service, _ = build(finished(COMPLETED, "Approved."))
    service.start(capacity=20, weeks=2)

    planning_cli.run(service, ["--metrics"])

    out = capsys.readouterr().out
    assert "Sprint: 1" in out
    assert "1. agent_proposal · now" in out


def test_questions_with_options_are_answered_by_number(replies, capsys):
    service, workflow = build(waiting(ASKS, [LANGUAGE]), finished(COMPLETED, "Published as sprint sprint-1."))
    replies.extend(["1"])
    planning_cli.run(service, ["--capacity", "20", "--weeks", "2"])
    assert "[Language] Which language?" in capsys.readouterr().out
    assert [call[2] for call in workflow.calls if call[0] == "answer"] == [[PYTHON]]  # a completed planning also asks for the publication
