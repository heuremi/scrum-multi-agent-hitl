import pytest

from agent_flow.domain.development import Development, MachineBusy, Status
from agent_flow.domain.outcomes import COMPLETED, PLAN_LIMIT_REACHED
from agent_flow.domain.task import Task, TaskInProgress
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository


def task(key, *developments):
    return Task(key, list(developments))


def test_a_new_task_has_no_developments():
    assert MemoryTaskRepository().get("SCRUM-1") == Task("SCRUM-1")


def test_changes_are_kept_only_after_save():
    tasks = MemoryTaskRepository()
    tasks.save(task("SCRUM-1", Development("d1", "SCRUM-1", "m1")))

    loaded = tasks.get("SCRUM-1")
    loaded.current_development().stop()

    assert tasks.get("SCRUM-1").current_development().status == Status.RUNNING
    tasks.save(loaded)
    assert tasks.get("SCRUM-1").current_development().status == Status.STOPPED


def test_rejects_a_second_open_development_of_the_same_task():
    """Two people loaded the task before either saved."""
    tasks = MemoryTaskRepository()
    tasks.save(task("SCRUM-1", Development("d1", "SCRUM-1", "m1")))

    with pytest.raises(TaskInProgress):
        tasks.save(task("SCRUM-1", Development("d2", "SCRUM-1", "m2")))


def test_rejects_an_open_development_of_a_completed_task():
    tasks = MemoryTaskRepository()
    tasks.save(task("SCRUM-1", Development("d1", "SCRUM-1", "m1", status=Status.FINISHED, outcome=COMPLETED)))

    with pytest.raises(TaskInProgress):
        tasks.save(task("SCRUM-1", Development("d2", "SCRUM-1", "m2")))


def test_rejects_a_second_open_development_on_the_same_machine():
    tasks = MemoryTaskRepository()
    tasks.save(task("SCRUM-1", Development("d1", "SCRUM-1", "m1")))

    with pytest.raises(MachineBusy):
        tasks.save(task("SCRUM-2", Development("d2", "SCRUM-2", "m1")))


def test_finds_the_open_development_of_a_machine():
    tasks = MemoryTaskRepository()
    tasks.save(task("SCRUM-1", Development("d1", "SCRUM-1", "m1", status=Status.ABANDONED)))
    tasks.save(task("SCRUM-2", Development("d2", "SCRUM-2", "m1", status=Status.WAITING)))

    assert tasks.open_development_on("m1").id == "d2"
    assert tasks.open_development_on("m2") is None


def test_finds_a_development_by_id():
    tasks = MemoryTaskRepository()
    first = Development("d1", "SCRUM-1", "m1")
    first.finish(PLAN_LIMIT_REACHED, "The plan was not approved.")
    tasks.save(task("SCRUM-1", first, Development("d2", "SCRUM-1", "m1")))

    found = tasks.development("d1")

    assert found.task_key == "SCRUM-1"
    assert found.status == Status.FINISHED
    assert tasks.development("nope") is None
