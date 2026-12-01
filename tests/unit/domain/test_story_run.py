import pytest

from agent_flow.domain.backlog import Backlog, NoRun, RunInProgress
from agent_flow.domain.question import InvalidReply
from agent_flow.domain.story_run import Flow, NotRunOwner, RunStatus, StoriesAlreadySaved, StoryRun, WrongRunStatus
from tests.fakes import QUESTION

MACHINE = "this-machine"
TEACHERS = {"selected": ["Teachers"], "other": "", "unknown": False}


def run(status=RunStatus.RUNNING):
    return StoryRun("r1", "b1", Flow.ADD, MACHINE, status=status)


def test_a_question_waits_and_the_answer_runs_again():
    story_run = run()
    story_run.wait_for_answer("Who uses it?")
    assert (story_run.status, story_run.question) == (RunStatus.WAITING, "Who uses it?")

    story_run.answer(MACHINE, "Students")
    assert (story_run.status, story_run.question) == (RunStatus.RUNNING, None)


def test_questions_with_options_wait_for_one_fitting_answer_each():
    story_run = run()
    story_run.wait_for_answer("The Product Owner asks:", [QUESTION])

    with pytest.raises(InvalidReply):
        story_run.answer(MACHINE, "Teachers")
    assert story_run.status == RunStatus.WAITING

    story_run.answer(MACHINE, [TEACHERS])
    assert (story_run.status, story_run.question, story_run.questions) == (RunStatus.RUNNING, None, [])


@pytest.mark.parametrize("status", [RunStatus.RUNNING, RunStatus.STOPPED, RunStatus.FINISHED])
def test_only_a_waiting_run_takes_an_answer(status):
    with pytest.raises(WrongRunStatus):
        run(status).answer(MACHINE, "Students")


def test_a_stopped_run_can_be_retried():
    story_run = run(RunStatus.STOPPED)
    story_run.retry(MACHINE)
    assert story_run.status == RunStatus.RUNNING


@pytest.mark.parametrize("status", [RunStatus.RUNNING, RunStatus.WAITING, RunStatus.FINISHED, RunStatus.ABANDONED])
def test_other_runs_cannot_be_retried(status):
    with pytest.raises(WrongRunStatus):
        run(status).retry(MACHINE)


def test_the_run_keeps_running_until_the_tracker_has_its_saved_stories():
    story_run = run()
    story_run.save_stories(["US-1", "US-2"], "US-3: refinement rejected, the previous version stays")
    assert (story_run.status, story_run.stories_saved()) == (RunStatus.RUNNING, True)

    story_run.tracked("US-1", "US-1: saved as MOCK-1")
    story_run.tracked("US-2", "US-2: saved as MOCK-2")
    story_run.finish()

    assert story_run.to_track == []
    assert story_run.summary.splitlines() == [
        "US-3: refinement rejected, the previous version stays",
        "US-1: saved as MOCK-1",
        "US-2: saved as MOCK-2",
    ]
    assert (story_run.status, story_run.is_open()) == (RunStatus.FINISHED, False)


def test_the_first_tracked_line_starts_an_empty_summary():
    story_run = run()
    story_run.save_stories(["US-1"], "")
    story_run.tracked("US-1", "US-1: saved as MOCK-1")
    assert story_run.summary == "US-1: saved as MOCK-1"


def test_a_run_whose_stories_are_saved_cannot_be_abandoned():
    story_run = run(RunStatus.STOPPED)
    story_run.save_stories(["US-1"], "")
    with pytest.raises(StoriesAlreadySaved):
        story_run.abandon(MACHINE)


@pytest.mark.parametrize("status", [RunStatus.WAITING, RunStatus.STOPPED])
def test_a_waiting_or_stopped_run_can_be_abandoned(status):
    story_run = run(status)
    story_run.abandon(MACHINE)
    assert story_run.status == RunStatus.ABANDONED


@pytest.mark.parametrize("status", [RunStatus.RUNNING, RunStatus.FINISHED])
def test_a_running_or_finished_run_cannot_be_abandoned(status):
    with pytest.raises(WrongRunStatus):
        run(status).abandon(MACHINE)


@pytest.mark.parametrize("action, args", [("answer", ["Students"]), ("retry", []), ("abandon", [])])
def test_only_the_machine_that_started_it_can_continue_it(action, args):
    with pytest.raises(NotRunOwner):
        getattr(run(RunStatus.STOPPED if action == "retry" else RunStatus.WAITING), action)("other-machine", *args)


def test_a_backlog_starts_one_run_at_a_time():
    backlog = Backlog("b1", "Write the stories", "Context")
    first = backlog.start_run("r1", Flow.GENERATE, MACHINE)

    with pytest.raises(RunInProgress):
        backlog.start_run("r2", Flow.ADD, MACHINE)

    first.finish()
    second = backlog.start_run("r2", Flow.ADD, MACHINE)
    assert backlog.current_run() is second
    assert (second.backlog_id, second.flow, second.machine) == ("b1", Flow.ADD, MACHINE)


def test_a_backlog_without_runs_has_no_current_run():
    with pytest.raises(NoRun):
        Backlog("b1", "Write the stories", "Context").current_run()
