import pytest

from agent_flow.domain.development import Development, NotOwner, Status, WrongStatus
from agent_flow.domain.outcomes import COMPLETED, PLAN_LIMIT_REACHED

MACHINE = "this-machine"


def development(status=Status.RUNNING, outcome=None):
    return Development("d1", "SCRUM-1", MACHINE, status=status, outcome=outcome)


def test_a_new_development_is_running():
    assert development().status == Status.RUNNING
    assert development().is_open()


def test_waiting_development_takes_an_answer():
    waiting = development()
    waiting.wait_for_answer("Is the plan OK?")

    waiting.answer(MACHINE)

    assert waiting.status == Status.RUNNING
    assert waiting.question is None


def test_only_the_machine_that_started_it_can_answer():
    waiting = development(Status.WAITING)

    with pytest.raises(NotOwner):
        waiting.answer("other-machine")


@pytest.mark.parametrize("status", [Status.RUNNING, Status.STOPPED, Status.FINISHED, Status.ABANDONED])
def test_only_a_waiting_development_takes_an_answer(status):
    with pytest.raises(WrongStatus):
        development(status).answer(MACHINE)


def test_stopped_development_can_be_retried():
    stopped = development(Status.STOPPED)

    stopped.retry(MACHINE)

    assert stopped.status == Status.RUNNING


@pytest.mark.parametrize("status", [Status.RUNNING, Status.WAITING, Status.FINISHED, Status.ABANDONED])
def test_only_a_stopped_development_can_be_retried(status):
    with pytest.raises(WrongStatus):
        development(status).retry(MACHINE)


@pytest.mark.parametrize("status", [Status.WAITING, Status.STOPPED])
def test_waiting_or_stopped_development_can_be_abandoned(status):
    open_development = development(status)

    open_development.question = "Is the plan OK?"

    open_development.abandon(MACHINE)

    assert open_development.status == Status.ABANDONED
    assert open_development.question is None
    assert not open_development.is_open()


@pytest.mark.parametrize("status", [Status.RUNNING, Status.FINISHED, Status.ABANDONED])
def test_running_or_closed_development_cannot_be_abandoned(status):
    with pytest.raises(WrongStatus):
        development(status).abandon(MACHINE)


def test_only_the_machine_that_started_it_can_abandon():
    with pytest.raises(NotOwner):
        development(Status.WAITING).abandon("other-machine")


def test_finished_with_completed_is_completed():
    finished = development()
    finished.finish(COMPLETED, "Committed.")

    assert finished.is_completed()
    assert not finished.is_open()
    assert finished.summary == "Committed."


def test_finished_with_another_outcome_is_not_completed():
    assert not development(Status.FINISHED, PLAN_LIMIT_REACHED).is_completed()
