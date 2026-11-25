import pytest

from agent_flow.domain.backlog import Backlog, NoRun, RunInProgress
from agent_flow.domain.story_run import Flow, NotRunOwner, RunStatus, StoryRun, WrongRunStatus

MACHINE = "this-machine"


def run(status=RunStatus.RUNNING):
    return StoryRun("r1", "b1", Flow.ADD, MACHINE, status=status)


def test_a_question_waits_and_the_answer_runs_again():
    story_run = run()
    story_run.wait_for_answer("Who uses it?")
    assert (story_run.status, story_run.question) == (RunStatus.WAITING, "Who uses it?")

    story_run.answer(MACHINE)
    assert (story_run.status, story_run.question) == (RunStatus.RUNNING, None)


@pytest.mark.parametrize("status", [RunStatus.RUNNING, RunStatus.STOPPED, RunStatus.FINISHED])
def test_only_a_waiting_run_takes_an_answer(status):
    with pytest.raises(WrongRunStatus):
        run(status).answer(MACHINE)


def test_a_stopped_run_can_be_retried():
    story_run = run(RunStatus.STOPPED)
    story_run.retry(MACHINE)
    assert story_run.status == RunStatus.RUNNING


@pytest.mark.parametrize("status", [RunStatus.RUNNING, RunStatus.WAITING, RunStatus.FINISHED, RunStatus.ABANDONED])
def test_other_runs_cannot_be_retried(status):
    with pytest.raises(WrongRunStatus):
        run(status).retry(MACHINE)


def test_finish_keeps_the_summary_and_closes_the_run():
    story_run = run(RunStatus.WAITING)
    story_run.finish("US-1: saved as MOCK-1")
    assert (story_run.status, story_run.summary, story_run.is_open()) == (RunStatus.FINISHED, "US-1: saved as MOCK-1", False)


@pytest.mark.parametrize("status", [RunStatus.WAITING, RunStatus.STOPPED])
def test_a_waiting_or_stopped_run_can_be_abandoned(status):
    story_run = run(status)
    story_run.abandon(MACHINE)
    assert story_run.status == RunStatus.ABANDONED


@pytest.mark.parametrize("status", [RunStatus.RUNNING, RunStatus.FINISHED])
def test_a_running_or_finished_run_cannot_be_abandoned(status):
    with pytest.raises(WrongRunStatus):
        run(status).abandon(MACHINE)


@pytest.mark.parametrize("action", ["answer", "retry", "abandon"])
def test_only_the_machine_that_started_it_can_continue_it(action):
    with pytest.raises(NotRunOwner):
        getattr(run(RunStatus.STOPPED if action == "retry" else RunStatus.WAITING), action)("other-machine")


def test_a_backlog_starts_one_run_at_a_time():
    backlog = Backlog("b1", "Write the stories", "Context")
    first = backlog.start_run("r1", Flow.GENERATE, MACHINE)

    with pytest.raises(RunInProgress):
        backlog.start_run("r2", Flow.ADD, MACHINE)

    first.finish("")
    second = backlog.start_run("r2", Flow.ADD, MACHINE)
    assert backlog.current_run() is second
    assert (second.backlog_id, second.flow, second.machine) == ("b1", Flow.ADD, MACHINE)


def test_a_backlog_without_runs_has_no_current_run():
    with pytest.raises(NoRun):
        Backlog("b1", "Write the stories", "Context").current_run()
