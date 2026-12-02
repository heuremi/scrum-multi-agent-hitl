import pytest

from agent_flow.domain.development import Development, NotOwner, Status, WrongStatus
from agent_flow.domain.outcomes import COMPLETED, PLAN_LIMIT_REACHED
from agent_flow.domain.question import InvalidReply

MACHINE = "this-machine"
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}


def development(status=Status.RUNNING, outcome=None):
    return Development("d1", "SCRUM-1", MACHINE, status=status, outcome=outcome)


def test_a_new_development_is_running():
    assert development().status == Status.RUNNING
    assert development().is_open()


def test_waiting_development_takes_an_answer():
    waiting = development()
    waiting.wait_for_answer("Is the plan OK?")

    waiting.answer(MACHINE, "yes")

    assert waiting.status == Status.RUNNING
    assert waiting.question is None


def test_only_the_machine_that_started_it_can_answer():
    waiting = development(Status.WAITING)

    with pytest.raises(NotOwner):
        waiting.answer("other-machine", "yes")


@pytest.mark.parametrize("status", [Status.RUNNING, Status.STOPPED, Status.FINISHED, Status.ABANDONED])
def test_only_a_waiting_development_takes_an_answer(status):
    with pytest.raises(WrongStatus):
        development(status).answer(MACHINE, "yes")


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


def test_questions_with_options_wait_until_answered():
    development = Development("d1", "SCRUM-1", "m")
    development.wait_for_answer("The Developer needs your answers to go on.", [LANGUAGE])
    assert development.questions == [LANGUAGE]
    development.answer("m", [PYTHON])
    assert (development.status, development.question, development.questions) == (Status.RUNNING, None, [])


def test_questions_with_options_are_not_answered_with_a_text():
    development = Development("d1", "SCRUM-1", "m")
    development.wait_for_answer("The Developer needs your answers to go on.", [LANGUAGE])
    with pytest.raises(InvalidReply):
        development.answer("m", "Python")
    assert development.status == Status.WAITING and development.questions == [LANGUAGE]


def test_abandoning_clears_the_questions():
    development = Development("d1", "SCRUM-1", "m")
    development.wait_for_answer("Q", [LANGUAGE])
    development.abandon("m")
    assert development.questions == []
