import pytest

from agent_flow.application.use_cases.user_stories import StoriesSaved, StoryRunFailed, UserStories
from agent_flow.domain.backlog import Backlog, BacklogNotFound, StoryNotFound
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, PENDING, REJECTED, new_story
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


def story(number, **changes):
    return {**new_story(number, DRAFT), **changes}


def service(*steps, backlogs=None):
    workflow = FakeStoryWorkflow(steps)
    tracker = FakeStoryTracker()
    backlogs = backlogs or MemoryBacklogRepository()
    return UserStories(backlogs, workflow, tracker), workflow, tracker, backlogs


def saved_backlog(*stories):
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", list(stories)))
    return backlogs


def test_generate_starts_with_an_empty_backlog():
    stories, workflow, _, backlogs = service(waiting())

    stories.generate("Write the stories", "Context")

    _, _, backlog = workflow.calls[0]
    assert backlog.stories == []
    assert backlogs.get(backlog.id).instruction == "Write the stories"


def test_generate_waits_for_the_human_and_answer_goes_to_the_same_run():
    stories, workflow, _, _ = service(waiting("Who uses it?"), reviewed())

    run = stories.generate("Write the stories", "Context")
    assert run.step == waiting("Who uses it?")

    answered = stories.answer(run.id, "Students")
    assert workflow.calls[1] == ("answer", run.id, "Students")
    assert answered.id == run.id
    assert isinstance(answered.step, StoriesSaved)


def test_generate_saves_every_story_and_only_the_approved_ones_in_the_tracker():
    stories, _, tracker, backlogs = service(
        reviewed(new=[story(1, status=APPROVED), story(2, status=REJECTED)], context="Context + answers")
    )

    run = stories.generate("Write the stories", "Context")

    backlog = backlogs.get(run.step.backlog_id)
    assert backlog.context == "Context + answers"
    assert [(s["id"], s["status"], s["tracker_key"]) for s in backlog.stories] == [
        ("US-1", APPROVED, "FAKE-1"),
        ("US-2", REJECTED, ""),
    ]
    assert len(tracker.stories) == 1
    assert run.step.summary == "US-1: saved as FAKE-1\nUS-2: rejected (tracker not changed)"


def test_add_gives_the_next_id_to_the_new_story():
    stories, workflow, _, backlogs = service(
        reviewed(new=[story(1, status=APPROVED)]), backlogs=saved_backlog(story(1), story(2))
    )

    stories.add("b1", "Students can log out")

    assert workflow.calls[0][3] == "Students can log out"
    assert [s["id"] for s in backlogs.get("b1").stories] == ["US-1", "US-2", "US-3"]


def test_add_fails_for_an_unknown_backlog():
    stories, *_ = service()
    with pytest.raises(BacklogNotFound):
        stories.add("b9", "Students can log out")


def test_refine_sends_the_story_reopened_with_the_feedback():
    stories, workflow, _, _ = service(waiting(), backlogs=saved_backlog(story(1, status=APPROVED)))

    stories.refine("b1", "US-1", "Add SSO")

    sent = workflow.calls[0][3]
    assert sent["status"] == PENDING
    assert sent["feedback_history"] == ["Add SSO"]


def test_refine_fails_for_an_unknown_story():
    stories, *_ = service(backlogs=saved_backlog(story(1)))
    with pytest.raises(StoryNotFound):
        stories.refine("b1", "US-9", "Add SSO")


def test_an_approved_refinement_updates_the_tracked_issue():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=APPROVED, tracker_key="MOCK-7", i_want="to log in with SSO")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    run = stories.refine("b1", "US-1", "Add SSO")

    assert backlogs.get("b1").story("US-1")["i_want"] == "to log in with SSO"
    assert tracker.stories == []
    assert tracker.updates[0][:2] == ("MOCK-7", "to log in with SSO")
    assert run.step.summary == "US-1: updated MOCK-7"


def test_an_approved_refinement_of_an_untracked_story_creates_the_issue():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=APPROVED)]), backlogs=saved_backlog(story(1, status=REJECTED))
    )

    stories.refine("b1", "US-1", "Add SSO")

    assert backlogs.get("b1").story("US-1")["tracker_key"] == "FAKE-1"
    assert tracker.updates == []


def test_a_rejected_refinement_keeps_the_previous_version():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=REJECTED, i_want="something else")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    run = stories.refine("b1", "US-1", "Add SSO")

    assert backlogs.get("b1").story("US-1")["i_want"] == "to log in"
    assert tracker.stories == tracker.updates == []
    assert run.step.summary == "US-1: refinement rejected, the previous version stays"


def test_a_refinement_that_needs_human_validation_keeps_the_approved_version():
    stories, _, tracker, backlogs = service(
        reviewed(refined=[story(1, status=NEEDS_HUMAN_VALIDATION, tracker_key="MOCK-7", i_want="something else")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    run = stories.refine("b1", "US-1", "Add SSO")

    assert backlogs.get("b1").story("US-1")["status"] == APPROVED
    assert backlogs.get("b1").story("US-1")["i_want"] == "to log in"
    assert tracker.stories == tracker.updates == []
    assert run.step.summary == "US-1: refinement needs_human_validation, the previous version stays"


class BrokenTracker(FakeStoryTracker):
    def create_story(self, summary, description):
        raise OSError("Jira is down")


def test_a_tracker_error_keeps_the_review_and_the_next_save_sends_the_story():
    backlogs = saved_backlog(story(1))
    broken, *_ = service(reviewed(new=[story(2, status=APPROVED)]), backlogs=backlogs)
    broken.tracker = BrokenTracker()

    with pytest.raises(OSError):
        broken.add("b1", "log out")
    assert backlogs.get("b1").story("US-2")["status"] == APPROVED

    stories, _, tracker, _ = service(reviewed(new=[story(3, status=REJECTED)]), backlogs=backlogs)
    run = stories.add("b1", "log in with SSO")

    assert backlogs.get("b1").story("US-2")["tracker_key"] == "FAKE-1"
    assert run.step.summary.splitlines() == ["US-3: rejected (tracker not changed)", "US-2: saved as FAKE-1"]


def test_a_workflow_error_tells_which_run_stopped():
    stories, *_ = service(RuntimeError("API down"), backlogs=saved_backlog(story(1)))

    with pytest.raises(StoryRunFailed) as stopped:
        stories.add("b1", "log out")

    assert stopped.value.run_id
    assert isinstance(stopped.value.__cause__, RuntimeError)


def test_retry_continues_the_same_run():
    stories, workflow, _, _ = service(reviewed(new=[story(1, status=APPROVED)]), backlogs=saved_backlog())
    workflow.backlog_id = "b1"

    run = stories.retry("run-1")

    assert workflow.calls == [("retry", "run-1")]
    assert run.id == "run-1"
    assert isinstance(run.step, StoriesSaved)
