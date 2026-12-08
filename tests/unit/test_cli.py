import pytest

from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.domain.development import Development, Status
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.task import Task
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.cli import development as cli
from tests.fakes import FakeDevelopmentWorkflow, finished, planned_sprints, waiting

MACHINE = "this-machine"
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}


def run_now(job):
    job()


def build(*results, developments=(), records=(), sprints=None):
    tasks = MemoryTaskRepository()
    for development in developments:
        tasks.save(Task(development.task_key, [development]))
    workflow = FakeDevelopmentWorkflow(results, records)
    sprints = sprints if sprints is not None else planned_sprints("SCRUM-1", "SCRUM-2")
    return TaskDevelopment(tasks, sprints, workflow, MemoryDevelopmentHistory(), MACHINE, run_now), workflow


def existing(status, machine=MACHINE, **fields):
    return Development("d1", "SCRUM-1", machine, status=status, **fields)


@pytest.fixture
def replies(monkeypatch):
    """What the human types, in order."""
    typed = []
    monkeypatch.setattr("builtins.input", lambda prompt="": typed.pop(0))
    return typed


def test_develops_a_task_until_it_finishes(replies, capsys):
    service, workflow = build(waiting("Is the branch OK?"), waiting("Is the plan OK?"), finished(COMPLETED, "Committed."))
    replies.extend(["yes", "split it"])

    cli.run(service, ["scrum-1"])

    out = capsys.readouterr().out
    assert "Is the branch OK?" in out and "Is the plan OK?" in out
    assert "Outcome: completed" in out and "Committed." in out
    assert [call[0] for call in workflow.calls] == ["start", "answer", "answer"]
    assert workflow.calls[-1][2] == "split it"
    assert service.current("SCRUM-1").status == Status.FINISHED


def test_asks_for_the_key_until_it_is_valid(replies, capsys):
    service, _ = build(finished())
    replies.extend(["not a key", "SCRUM-1"])

    cli.run(service, [])

    assert "is not an issue key" in capsys.readouterr().out
    assert service.current("SCRUM-1").status == Status.FINISHED


def test_continues_the_open_development_of_this_machine(replies):
    service, workflow = build(finished(), developments=[existing(Status.WAITING, question="Is the plan OK?")])
    replies.append("yes")

    cli.run(service, ["SCRUM-1"])

    assert workflow.calls == [("answer", "d1", "yes")]


def test_a_stopped_step_is_retried_when_confirmed(replies):
    service, workflow = build(finished(), developments=[existing(Status.STOPPED)])
    replies.append("y")

    cli.run(service, ["SCRUM-1"])

    assert workflow.calls == [("retry", "d1")]
    assert service.current("SCRUM-1").status == Status.FINISHED


def test_a_stopped_step_is_left_as_is_when_not_confirmed(replies, capsys):
    service, workflow = build(developments=[existing(Status.STOPPED)])
    replies.append("n")

    cli.run(service, ["SCRUM-1"])

    assert workflow.calls == []
    assert "The development of SCRUM-1 is stopped." in capsys.readouterr().out


def test_a_failed_step_is_not_retried_without_asking(replies):
    service, workflow = build(RuntimeError("agent crashed"), finished())
    replies.append("y")

    cli.run(service, ["SCRUM-1"])

    assert [call[0] for call in workflow.calls] == ["start", "retry"]


def test_a_task_open_on_another_machine_is_not_continued(capsys):
    service, workflow = build(developments=[existing(Status.WAITING, machine="other-machine")])

    cli.run(service, ["SCRUM-1"])

    assert "SCRUM-1 already has an open development" in capsys.readouterr().out
    assert workflow.calls == []


def test_a_busy_machine_cannot_start_another_task(capsys):
    service, workflow = build(developments=[existing(Status.WAITING)])

    cli.run(service, ["SCRUM-2"])

    assert "This machine is already developing SCRUM-1" in capsys.readouterr().out
    assert workflow.calls == []


def test_abandon_closes_the_open_development(capsys):
    service, _ = build(developments=[existing(Status.WAITING)])

    cli.run(service, ["--abandon", "scrum-1"])

    assert service.current("SCRUM-1").status == Status.ABANDONED
    assert "abandoned" in capsys.readouterr().out


def test_metrics_shows_the_records_of_a_finished_development(capsys):
    record = {"kind": "agent_run", "at": "2026-11-19T10:00:00Z", "action": "plan"}
    service, _ = build(
        developments=[existing(Status.FINISHED, outcome=COMPLETED, summary="Committed.")],
        records=[record],
    )

    cli.run(service, ["--metrics", "SCRUM-1"])

    out = capsys.readouterr().out
    assert "Outcome: completed" in out
    assert "1. agent_run · 2026-11-19T10:00:00Z" in out
    assert "action: plan" in out


def test_metrics_of_an_unfinished_development_shows_its_status(capsys):
    service, _ = build(developments=[existing(Status.WAITING)])

    cli.run(service, ["--metrics", "SCRUM-1"])

    assert "The development of SCRUM-1 is waiting" in capsys.readouterr().out


def test_questions_with_options_are_answered_by_number(replies, capsys):
    service, workflow = build(waiting("The Developer needs your answers to go on.", [LANGUAGE]), finished(COMPLETED, "Committed."))
    replies.extend(["1"])
    cli.run(service, ["scrum-1"])
    assert "[Language] Which language?" in capsys.readouterr().out
    assert workflow.calls[-1][2] == [PYTHON]


def test_without_a_planned_sprint_the_cli_says_so(capsys):
    service, workflow = build(sprints=MemorySprintRepository())

    cli.run(service, ["SCRUM-1"])

    assert "No sprint has been planned" in capsys.readouterr().out
    assert workflow.calls == []


def test_a_task_outside_the_sprint_is_not_started(capsys):
    service, workflow = build(sprints=planned_sprints("SCRUM-2"))

    cli.run(service, ["SCRUM-1"])

    assert "SCRUM-1 is not a task of sprint 1" in capsys.readouterr().out
    assert workflow.calls == []


def test_an_open_development_continues_after_its_task_left_the_sprint(replies):
    service, workflow = build(
        finished(), developments=[existing(Status.WAITING, question="Is the plan OK?")], sprints=planned_sprints("SCRUM-2")
    )
    replies.append("yes")

    cli.run(service, ["SCRUM-1"])

    assert workflow.calls == [("answer", "d1", "yes")]
