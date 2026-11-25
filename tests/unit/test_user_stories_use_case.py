import pytest

from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog, BacklogExists, NoBacklog, RunInProgress, StoryNotFound
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, PENDING, REJECTED, new_story
from agent_flow.domain.story_run import Flow, RunStatus, StoriesAlreadySaved, WrongRunStatus
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from tests.fakes import FakeStoryTracker, FakeStoryWorkflow, reviewed, waiting

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


MACHINE = "this-machine"


def story(number, **changes):
    return {**new_story(number, DRAFT), **changes}


def service(*steps, backlogs=None):
    workflow = FakeStoryWorkflow(steps)
    tracker = FakeStoryTracker()
    backlogs = backlogs or MemoryBacklogRepository()
    return UserStories(backlogs, workflow, tracker, MACHINE, run_now), workflow, tracker, backlogs


def run_now(job):
    job()


def current(backlogs):
    return backlogs.get().current_run()


def saved_backlog(*stories):
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", list(stories)))
    return backlogs


def test_generate_starts_a_run_on_an_empty_backlog():
    stories, workflow, _, backlogs = service(waiting())

    run = stories.generate("Write the stories", "Context")

    _, run_id, backlog = workflow.calls[0]
    assert backlog.stories == []
    assert run_id == run.id
    assert run.flow == Flow.GENERATE
    assert backlogs.get().instruction == "Write the stories"


def test_a_question_leaves_the_run_waiting_and_the_answer_goes_to_the_same_run():
    stories, workflow, _, backlogs = service(waiting("Who uses it?"), reviewed())

    run = stories.generate("Write the stories", "Context")
    assert (current(backlogs).status, current(backlogs).question) == (RunStatus.WAITING, "Who uses it?")

    stories.answer("Students")

    assert workflow.calls[1] == ("answer", run.id, "Students")
    assert current(backlogs).status == RunStatus.FINISHED


def test_a_call_returns_the_run_while_its_step_runs_in_the_background():
    jobs = []
    stories = UserStories(MemoryBacklogRepository(), FakeStoryWorkflow([waiting()]), FakeStoryTracker(), MACHINE, jobs.append)

    run = stories.generate("Write the stories", "Context")

    assert run.status == RunStatus.RUNNING
    assert stories.current_run().status == RunStatus.RUNNING
    jobs[0]()
    assert stories.current_run().status == RunStatus.WAITING


def test_generate_saves_every_story_and_only_the_approved_ones_in_the_tracker():
    stories, _, tracker, backlogs = service(
        reviewed(new=[story(1, status=APPROVED), story(2, status=REJECTED)], context="Context + answers")
    )

    stories.generate("Write the stories", "Context")

    backlog = backlogs.get()
    assert backlog.context == "Context + answers"
    assert [(s["id"], s["status"], s["tracker_key"]) for s in backlog.stories] == [
        ("US-1", APPROVED, "FAKE-1"),
        ("US-2", REJECTED, ""),
    ]
    assert len(tracker.stories) == 1
    assert current(backlogs).summary == "US-1: saved as FAKE-1\nUS-2: rejected (tracker not changed)"
    assert backlog.current_run().status == RunStatus.FINISHED


def test_add_gives_the_next_id_to_the_new_story():
    stories, workflow, _, backlogs = service(
        reviewed(new=[story(1, status=APPROVED)]), backlogs=saved_backlog(story(1), story(2))
    )

    stories.add("Students can log out")

    assert workflow.calls[0][3] == "Students can log out"
    assert [s["id"] for s in backlogs.get().stories] == ["US-1", "US-2", "US-3"]


def test_add_fails_before_the_backlog_is_generated():
    stories, *_ = service()
    with pytest.raises(NoBacklog):
        stories.add("Students can log out")


def test_the_backlog_is_generated_only_once():
    stories, workflow, _, _ = service(backlogs=saved_backlog())
    with pytest.raises(BacklogExists):
        stories.generate("Write the stories", "Context")
    assert workflow.calls == []


def test_a_backlog_has_one_open_run_at_a_time():
    stories, *_ = service(waiting(), backlogs=saved_backlog(story(1)))
    stories.add("log out")

    with pytest.raises(RunInProgress):
        stories.refine("US-1", "Add SSO")


def test_an_abandoned_run_lets_the_backlog_start_another():
    stories, _, _, backlogs = service(waiting(), waiting(), backlogs=saved_backlog(story(1)))
    stories.add("log out")

    assert stories.abandon().status == RunStatus.ABANDONED
    stories.refine("US-1", "Add SSO")
    assert (current(backlogs).flow, current(backlogs).status) == (Flow.REFINE, RunStatus.WAITING)


def test_refine_sends_the_story_reopened_with_the_feedback():
    stories, workflow, _, _ = service(waiting(), backlogs=saved_backlog(story(1, status=APPROVED)))

    stories.refine("US-1", "Add SSO")

    sent = workflow.calls[0][3]
    assert sent["status"] == PENDING
    assert sent["feedback_history"] == ["Add SSO"]


def test_refine_of_an_unknown_story_starts_no_run():
    stories, _, _, backlogs = service(backlogs=saved_backlog(story(1)))

    with pytest.raises(StoryNotFound):
        stories.refine("US-9", "Add SSO")
    assert backlogs.get().runs == []


def test_an_approved_refinement_updates_the_tracked_issue():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=APPROVED, tracker_key="MOCK-7", i_want="to log in with SSO")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["i_want"] == "to log in with SSO"
    assert tracker.stories == []
    assert tracker.updates[0][:2] == ("MOCK-7", "to log in with SSO")
    assert current(backlogs).summary == "US-1: updated MOCK-7"


def test_an_approved_refinement_of_an_untracked_story_creates_the_issue():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=APPROVED)]), backlogs=saved_backlog(story(1, status=REJECTED))
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["tracker_key"] == "FAKE-1"
    assert tracker.updates == []


def test_a_rejected_refinement_keeps_the_previous_version():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=REJECTED, i_want="something else")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["i_want"] == "to log in"
    assert tracker.stories == tracker.updates == []
    assert current(backlogs).summary == "US-1: refinement rejected, the previous version stays"


def test_a_refinement_that_needs_human_validation_keeps_the_approved_version():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=NEEDS_HUMAN_VALIDATION, tracker_key="MOCK-7", i_want="something else")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["status"] == APPROVED
    assert backlogs.get().story("US-1")["i_want"] == "to log in"
    assert tracker.stories == tracker.updates == []
    assert current(backlogs).summary == "US-1: refinement needs_human_validation, the previous version stays"


class BrokenTracker(FakeStoryTracker):
    def create_story(self, summary, description):
        raise OSError("Jira is down")


def test_a_tracker_error_keeps_the_review_and_the_next_save_sends_the_story():
    backlogs = saved_backlog(story(1))
    broken, *_ = service(reviewed(new=[story(2, status=APPROVED)]), backlogs=backlogs)
    broken.tracker = BrokenTracker()

    broken.add("log out")

    assert backlogs.get().story("US-2")["status"] == APPROVED
    assert current(backlogs).status == RunStatus.FINISHED
    assert current(backlogs).summary == "US-2: the tracker failed (Jira is down)"

    stories, _, tracker, _ = service(reviewed(new=[story(3, status=REJECTED)]), backlogs=backlogs)
    stories.add("log in with SSO")

    assert backlogs.get().story("US-2")["tracker_key"] == "FAKE-1"
    assert current(backlogs).summary.splitlines() == ["US-3: rejected (tracker not changed)", "US-2: saved as FAKE-1"]


def test_a_workflow_error_stops_the_run():
    stories, _, _, backlogs = service(RuntimeError("API down"), backlogs=saved_backlog(story(1)))

    stories.add("log out")

    assert current(backlogs).status == RunStatus.STOPPED


def test_retry_continues_the_same_run():
    stories, workflow, _, backlogs = service(
        RuntimeError("API down"), reviewed(new=[story(1, status=APPROVED)]), backlogs=saved_backlog()
    )
    stories.add("log out")

    run = stories.retry()

    assert workflow.calls[1] == ("retry", run.id)
    assert current(backlogs).status == RunStatus.FINISHED
    assert [s["id"] for s in backlogs.get().stories] == ["US-1"]


def test_a_waiting_run_cannot_be_retried():
    stories, workflow, _, _ = service(waiting("Who uses it?"), backlogs=saved_backlog())
    stories.add("log out")

    with pytest.raises(WrongRunStatus):
        stories.retry()
    assert len(workflow.calls) == 1


def test_a_finished_run_cannot_be_retried_or_answered():
    stories, *_ = service(reviewed(), backlogs=saved_backlog())
    stories.add("log out")

    with pytest.raises(WrongRunStatus):
        stories.retry()
    with pytest.raises(WrongRunStatus):
        stories.answer("aprobar")

def test_recover_stops_the_run_that_was_running_on_this_machine():
    backlogs = saved_backlog()
    backlog = backlogs.get()
    backlog.start_run("r1", Flow.ADD, MACHINE)
    backlogs.save(backlog)
    stories, *_ = service(backlogs=backlogs)

    stories.recover()

    assert current(backlogs).status == RunStatus.STOPPED


def test_recover_leaves_the_run_of_another_machine():
    backlogs = saved_backlog()
    backlog = backlogs.get()
    backlog.start_run("r1", Flow.ADD, "other-machine")
    backlogs.save(backlog)
    stories, *_ = service(backlogs=backlogs)

    stories.recover()

    assert current(backlogs).status == RunStatus.RUNNING


def test_recover_does_nothing_without_a_backlog():
    stories, _, _, backlogs = service()
    stories.recover()
    assert backlogs.get() is None


def test_recover_does_nothing_on_a_backlog_without_runs():
    backlogs = saved_backlog()
    stories, *_ = service(backlogs=backlogs)
    stories.recover()
    assert backlogs.get().runs == []


class TrackerThatTriesToAdd(FakeStoryTracker):
    """While it creates a story, someone tries to start another run on the backlog."""

    def __init__(self, stories):
        super().__init__()
        self.user_stories = stories
        self.errors = []

    def create_story(self, summary, description):
        try:
            self.user_stories.add("another story")
        except RunInProgress as error:
            self.errors.append(error)
        return super().create_story(summary, description)


def test_the_run_stays_running_until_the_tracker_has_every_story():
    backlogs = saved_backlog()
    stories, *_ = service(reviewed(new=[story(1, status=APPROVED), story(2, status=APPROVED)]), backlogs=backlogs)
    stories.tracker = TrackerThatTriesToAdd(stories)

    stories.add("log out")

    assert len(stories.tracker.errors) == 2
    assert current(backlogs).status == RunStatus.FINISHED
    assert current(backlogs).summary.splitlines() == ["US-1: saved as FAKE-1", "US-2: saved as FAKE-2"]
    assert len(backlogs.get().runs) == 1


class ProcessDied(BaseException):
    """Not an Exception, so nothing catches it: like the program closing in the middle."""


class DyingTracker(FakeStoryTracker):
    def create_story(self, summary, description):
        raise ProcessDied()


def test_a_retry_after_a_cut_while_tracking_sends_the_stories_without_saving_them_twice():
    backlogs = saved_backlog()
    new = [story(1, status=APPROVED)]
    stories, _, tracker, _ = service(reviewed(new=new), reviewed(new=new), backlogs=backlogs)
    stories.tracker = DyingTracker()
    with pytest.raises(ProcessDied):
        stories.add("log out")
    assert (current(backlogs).status, current(backlogs).to_track) == (RunStatus.RUNNING, ["US-1"])

    stories.tracker = tracker
    stories.recover()
    with pytest.raises(StoriesAlreadySaved):
        stories.abandon()
    stories.retry()

    assert [s["id"] for s in backlogs.get().stories] == ["US-1"]
    assert backlogs.get().story("US-1")["tracker_key"] == "FAKE-1"
    assert (current(backlogs).status, current(backlogs).summary) == (RunStatus.FINISHED, "US-1: saved as FAKE-1")
