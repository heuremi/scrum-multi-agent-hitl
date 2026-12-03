import pytest

from agent_flow.domain.development import Development, Status
from agent_flow.domain.outcomes import COMPLETED, PLAN_LIMIT_REACHED
from agent_flow.domain.task import (
    InvalidIssueKeyError,
    NoDevelopment,
    Task,
    TaskAlreadyDone,
    TaskInProgress,
    is_task_branch,
    normalize_issue_key,
)

MACHINE = "this-machine"


def task_with(*developments):
    return Task("SCRUM-1", list(developments))


def previous(status, outcome=None):
    return Development("old", "SCRUM-1", MACHINE, status=status, outcome=outcome)


def test_normalizes_the_issue_key():
    assert normalize_issue_key(" scrum-12 ") == "SCRUM-12"


@pytest.mark.parametrize("text", ["SCRUM", "12", "SCRUM 12", "-1", ""])
def test_rejects_text_that_is_not_an_issue_key(text):
    with pytest.raises(InvalidIssueKeyError):
        normalize_issue_key(text)


@pytest.mark.parametrize("branch", ["feature/SCRUM-1-login", "scrum-1", "SCRUM-1"])
def test_branch_of_the_task(branch):
    assert is_task_branch(branch, "SCRUM-1")


@pytest.mark.parametrize("branch", ["feature/SCRUM-12", "XSCRUM-1", "main", ""])
def test_branch_of_another_task(branch):
    assert not is_task_branch(branch, "SCRUM-1")


def test_a_new_task_starts_its_first_development():
    task = Task("SCRUM-1")

    development = task.start_development("d1", MACHINE)

    assert development == Development("d1", "SCRUM-1", MACHINE)
    assert task.current_development() is development


@pytest.mark.parametrize("status", [Status.RUNNING, Status.WAITING, Status.STOPPED])
def test_a_task_cannot_have_two_open_developments(status):
    with pytest.raises(TaskInProgress):
        task_with(previous(status)).start_development("d2", MACHINE)


def test_a_completed_task_cannot_be_developed_again():
    with pytest.raises(TaskAlreadyDone):
        task_with(previous(Status.FINISHED, COMPLETED)).start_development("d2", MACHINE)


@pytest.mark.parametrize("ended_badly", [previous(Status.FINISHED, PLAN_LIMIT_REACHED), previous(Status.ABANDONED)])
def test_a_task_that_ended_badly_can_be_developed_again(ended_badly):
    task = task_with(ended_badly)

    development = task.start_development("d2", MACHINE)

    assert task.current_development() is development
    assert len(task.developments) == 2


def test_a_task_without_developments_has_no_current_one():
    with pytest.raises(NoDevelopment):
        Task("SCRUM-1").current_development()


def test_the_finished_developments_leave_out_the_open_stopped_and_abandoned_ones():
    plan_limit = previous(Status.FINISHED, PLAN_LIMIT_REACHED)
    completed = previous(Status.FINISHED, COMPLETED)
    left_out = [previous(Status.ABANDONED), previous(Status.STOPPED), previous(Status.WAITING)]
    task = task_with(plan_limit, *left_out, completed)

    assert task.finished_developments() == [plan_limit, completed]
    assert Task("SCRUM-1").finished_developments() == []
