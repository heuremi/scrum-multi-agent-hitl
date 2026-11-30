import pytest

from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.domain.development import Development, DevelopmentEvent, EventKind, MachineBusy, NotOwner, Stage, Status, WrongStatus
from agent_flow.domain.outcomes import PLAN_LIMIT_REACHED
from agent_flow.domain.task import InvalidIssueKeyError, NoDevelopment, TaskAlreadyDone, TaskInProgress
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from tests.fakes import FakeDevelopmentWorkflow, finished, waiting

MACHINE = "this-machine"


def run_now(job):
    job()


def build(*results, tasks=None, machine=MACHINE, stages=()):
    workflow = FakeDevelopmentWorkflow(results, records=[{"kind": "agent_run"}], stages=stages)
    return TaskDevelopment(tasks or MemoryTaskRepository(), workflow, MemoryDevelopmentHistory(), machine, run_now), workflow


def test_start_runs_the_first_step_and_waits_for_the_answer():
    service, workflow = build(waiting("Is the branch OK?"))

    development = service.start(" scrum-1 ")

    assert development.task_key == "SCRUM-1"
    assert workflow.calls == [("start", development.id, "SCRUM-1")]
    current = service.current("SCRUM-1")
    assert current.status == Status.WAITING
    assert current.question == "Is the branch OK?"


def test_answer_runs_the_next_step():
    service, workflow = build(waiting(), finished("completed", "Committed."))
    development = service.start("SCRUM-1")

    service.answer("SCRUM-1", "yes")

    assert workflow.calls[-1] == ("answer", development.id, "yes")
    current = service.current("SCRUM-1")
    assert current.status == Status.FINISHED
    assert current.summary == "Committed."


def test_a_step_that_fails_leaves_the_development_stopped():
    service, _ = build(RuntimeError("OpenCode crashed"))

    service.start("SCRUM-1")

    assert service.current("SCRUM-1").status == Status.STOPPED


def test_retry_repeats_the_stopped_step():
    service, workflow = build(RuntimeError("OpenCode crashed"), waiting("Is the plan OK?"))
    development = service.start("SCRUM-1")

    service.retry("SCRUM-1")

    assert workflow.calls[-1] == ("retry", development.id)
    assert service.current("SCRUM-1").question == "Is the plan OK?"


def test_the_history_keeps_the_question_the_answer_and_the_result_in_order():
    service, _ = build(waiting("Is the plan OK?"), finished("completed", "Committed."))
    service.start("SCRUM-1")

    service.answer("SCRUM-1", "yes")

    assert service.events("SCRUM-1") == [
        DevelopmentEvent(EventKind.QUESTION, "", "Is the plan OK?"),
        DevelopmentEvent(EventKind.ANSWER, "", "yes"),
        DevelopmentEvent(EventKind.RESULT, "completed", "Committed."),
    ]


def test_the_history_marks_the_retried_step():
    service, _ = build(RuntimeError("OpenCode crashed"), waiting("Is the plan OK?"))
    service.start("SCRUM-1")

    service.retry("SCRUM-1")

    assert [event.kind for event in service.events("SCRUM-1")] == [EventKind.RETRY, EventKind.QUESTION]


def test_the_development_keeps_the_stage_the_workflow_reports():
    service, _ = build(waiting("Is the branch OK?"), waiting("Is the plan OK?"), stages=[Stage.PREPARE_REPO, Stage.PLAN])

    service.start("SCRUM-1")
    assert service.current("SCRUM-1").stage == Stage.PREPARE_REPO
    service.answer("SCRUM-1", "yes")
    assert service.current("SCRUM-1").stage == Stage.PLAN


def test_a_step_that_fails_keeps_the_stage_where_it_was_cut():
    service, _ = build(RuntimeError("OpenCode crashed"), stages=[Stage.CODE])

    service.start("SCRUM-1")

    current = service.current("SCRUM-1")
    assert current.status == Status.STOPPED
    assert current.stage == Stage.CODE


class BrokenHistory(MemoryDevelopmentHistory):
    def add(self, development_id, event):
        raise RuntimeError("The database is down")


def test_a_history_that_fails_does_not_stop_the_development():
    workflow = FakeDevelopmentWorkflow([waiting(), finished()])
    service = TaskDevelopment(MemoryTaskRepository(), workflow, BrokenHistory(), MACHINE, run_now)

    service.start("SCRUM-1")
    assert service.current("SCRUM-1").status == Status.WAITING
    service.answer("SCRUM-1", "yes")
    assert service.current("SCRUM-1").status == Status.FINISHED


def test_abandon_closes_the_development():
    service, _ = build(waiting())
    service.start("SCRUM-1")

    service.abandon("SCRUM-1")

    assert service.current("SCRUM-1").status == Status.ABANDONED


def test_an_abandoned_task_can_be_started_again():
    service, _ = build(waiting(), waiting())
    first = service.start("SCRUM-1")
    service.abandon("SCRUM-1")

    second = service.start("SCRUM-1")

    assert second.id != first.id
    assert service.current("SCRUM-1").id == second.id


def test_a_task_that_ended_badly_can_be_started_again():
    service, _ = build(finished(PLAN_LIMIT_REACHED, "Too many plans."), waiting())
    service.start("SCRUM-1")

    service.start("SCRUM-1")

    assert service.current("SCRUM-1").status == Status.WAITING


def test_a_completed_task_cannot_be_started_again():
    service, _ = build(finished())
    service.start("SCRUM-1")

    with pytest.raises(TaskAlreadyDone):
        service.start("SCRUM-1")


def test_a_task_in_progress_cannot_be_started_again():
    service, _ = build(waiting())
    service.start("SCRUM-1")

    with pytest.raises(TaskInProgress):
        service.start("SCRUM-1")


def test_a_machine_develops_one_task_at_a_time():
    service, _ = build(waiting())
    service.start("SCRUM-1")

    with pytest.raises(MachineBusy):
        service.start("SCRUM-2")


def test_another_machine_cannot_continue_the_development():
    tasks = MemoryTaskRepository()
    mine, _ = build(waiting(), tasks=tasks)
    other, _ = build(tasks=tasks, machine="other-machine")
    mine.start("SCRUM-1")

    with pytest.raises(NotOwner):
        other.answer("SCRUM-1", "yes")
    with pytest.raises(NotOwner):
        other.abandon("SCRUM-1")


def test_records_need_a_finished_development():
    service, _ = build(waiting(), finished())
    service.start("SCRUM-1")

    with pytest.raises(WrongStatus):
        service.records("SCRUM-1")

    service.answer("SCRUM-1", "yes")
    assert service.records("SCRUM-1") == [{"kind": "agent_run"}]


def test_list_shows_the_tasks_with_developments():
    tasks = MemoryTaskRepository()
    mine, _ = build(waiting(), tasks=tasks)
    other, _ = build(waiting(), tasks=tasks, machine="other-machine")
    mine.start("SCRUM-1")
    other.start("SCRUM-2")

    assert [task.key for task in mine.list_tasks()] == ["SCRUM-1", "SCRUM-2"]


def test_recover_stops_the_step_that_was_running():
    tasks = MemoryTaskRepository()
    tasks.save(build_task("SCRUM-1", Status.RUNNING, MACHINE))
    tasks.save(build_task("SCRUM-2", Status.RUNNING, "other-machine"))
    service, _ = build(tasks=tasks)

    service.recover()

    assert service.current("SCRUM-1").status == Status.STOPPED
    assert service.current("SCRUM-2").status == Status.RUNNING


def test_invalid_key_is_rejected():
    service, _ = build()

    with pytest.raises(InvalidIssueKeyError):
        service.start("not a key")


def test_a_task_without_developments_has_no_current_one():
    service, _ = build()

    with pytest.raises(NoDevelopment):
        service.current("SCRUM-1")


def build_task(key, status, machine):
    task = MemoryTaskRepository().get(key)
    task.developments.append(Development(f"{key}-dev", key, machine, status=status))
    return task


RECORDS = [
    {"kind": "agent_run", "agent": "developer", "action": "plan", "duration_s": 2.0, "usage": None, "questions": ["Why?"]},
    {"kind": "human_review", "stage": "plan", "approved": True, "feedback": ""},
    {"kind": "agent_run", "agent": "developer", "action": "code", "duration_s": 3.0, "usage": None, "questions": []},
    {"kind": "human_review", "stage": "code", "approved": False, "feedback": "add tests"},
]


def build_with_records(*results):
    workflow = FakeDevelopmentWorkflow(results, records=RECORDS)
    return TaskDevelopment(MemoryTaskRepository(), workflow, MemoryDevelopmentHistory(), MACHINE, run_now)


def test_metrics_of_the_finished_development():
    service = build_with_records(finished(PLAN_LIMIT_REACHED))
    service.start("SCRUM-1")

    metrics = service.metrics("SCRUM-1")

    assert metrics.duration_s == 5.0
    assert metrics.human_clarifications == 1
    assert metrics.human_revision_cost == 1
    assert (metrics.plan_approved, metrics.code_approved) == (True, False)


def test_the_summary_counts_every_finished_development_of_a_task():
    service = build_with_records(finished(PLAN_LIMIT_REACHED), finished(PLAN_LIMIT_REACHED))
    service.start("SCRUM-1")
    service.start("SCRUM-1")

    summary = service.metrics_summary()

    assert summary.developments == 2
    assert summary.code_reviewed == 2
    assert summary.code_acceptance_rate == 0.0

