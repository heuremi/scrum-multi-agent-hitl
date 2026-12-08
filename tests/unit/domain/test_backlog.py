import pytest

from agent_flow.domain.backlog import Backlog, BacklogExists, StoryNotFound
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, PENDING, REJECTED, new_story
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun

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


def backlog(*stories):
    return Backlog(id="b1", instruction="Write the stories", context="Context", stories=list(stories))


def test_story_finds_by_id():
    assert backlog(story(1), story(2)).story("US-2")["id"] == "US-2"


def test_story_fails_when_missing():
    with pytest.raises(StoryNotFound):
        backlog(story(1)).story("US-9")


def test_untracked_keeps_the_approved_stories_without_tracker_key():
    stories = backlog(
        story(1, status=APPROVED),
        story(2, status=APPROVED, tracker_key="MOCK-7"),
        story(3, status=REJECTED),
    )
    assert [s["id"] for s in stories.untracked()] == ["US-1"]


def test_add_numbers_the_first_story_as_one():
    assert backlog().add(story(7))["id"] == "US-1"


def test_add_appends_the_story():
    stories = backlog(story(1))
    stories.add(story(2))
    assert [s["id"] for s in stories.stories] == ["US-1", "US-2"]


def test_apply_refinement_replaces_the_story_when_it_is_approved():
    stories = backlog(story(1, status=APPROVED), story(2))
    assert stories.apply_refinement(story(1, status=APPROVED, i_want="to log in with SSO"))
    assert stories.story("US-1")["i_want"] == "to log in with SSO"
    assert [s["id"] for s in stories.stories] == ["US-1", "US-2"]


@pytest.mark.parametrize("status", [REJECTED, NEEDS_HUMAN_VALIDATION])
def test_apply_refinement_discards_a_refinement_that_is_not_approved(status):
    stories = backlog(story(1, status=APPROVED))
    assert not stories.apply_refinement(story(1, status=status, i_want="something else"))
    assert stories.story("US-1")["i_want"] == "to log in"
    assert stories.story("US-1")["status"] == APPROVED


def test_apply_refinement_fails_for_an_unknown_story():
    with pytest.raises(StoryNotFound):
        backlog(story(1)).apply_refinement(story(9, status=APPROVED))


def test_mark_tracked_saves_the_key():
    stories = backlog(story(1, status=PENDING))
    stories.mark_tracked("US-1", "MOCK-7")
    assert stories.story("US-1")["tracker_key"] == "MOCK-7"


def test_add_returns_the_story_with_its_final_id():
    stories = backlog(story(1))
    assert stories.add(story(2))["id"] == "US-2"


def test_add_renumbers_a_story_whose_number_was_taken():
    """Two people added a story at the same time: both drafts are US-2."""
    stories = backlog(story(1), story(2))
    assert stories.add(story(2, i_want="to log out"))["id"] == "US-3"
    assert stories.story("US-2")["i_want"] == "to log in"


def test_apply_refinement_keeps_the_tracker_key_of_the_backlog():
    """Another run saved the story in the tracker after this run started."""
    stories = backlog(story(1, status=APPROVED, tracker_key="MOCK-7"))
    stories.apply_refinement(story(1, status=APPROVED, tracker_key=""))
    assert stories.story("US-1")["tracker_key"] == "MOCK-7"


def abandon_generate(generated):
    run = generated.start_run("r1", Flow.GENERATE, "this-machine")
    run.stop()
    run.abandon("this-machine")


def test_a_backlog_whose_runs_were_abandoned_takes_a_new_instruction_and_context():
    abandoned = backlog()
    abandon_generate(abandoned)

    abandoned.generate_again("Write the MVP stories", "New context")

    assert (abandoned.instruction, abandoned.context) == ("Write the MVP stories", "New context")


@pytest.mark.parametrize("case", ["no runs", "saved stories", "finished run"])
def test_a_backlog_is_not_generated_again_once_it_has_something_saved(case):
    generated = backlog(story(1)) if case == "saved stories" else backlog()
    if case != "no runs":
        abandon_generate(generated)
    if case == "finished run":
        generated.start_run("r2", Flow.ADD, "this-machine").finish()

    with pytest.raises(BacklogExists):
        generated.generate_again("Write the stories", "Context")


def run(flow, status):
    return StoryRun("r", "b1", flow, "machine", status=status)


def test_the_kickoff_is_done_once_a_generate_run_finished():
    runs = [run(Flow.GENERATE, RunStatus.FINISHED), run(Flow.ADD, RunStatus.WAITING)]
    assert Backlog("b1", "Write the stories", "Context", runs=runs).kickoff_done()


@pytest.mark.parametrize(
    "runs",
    [
        [],
        [run(Flow.GENERATE, RunStatus.ABANDONED)],
        [run(Flow.GENERATE, RunStatus.WAITING)],
        # cut after saving the stories (none left to track): the goal is there, the kickoff is not
        [StoryRun("r", "b1", Flow.GENERATE, "machine", status=RunStatus.STOPPED, to_track=[])],
        [run(Flow.ADD, RunStatus.FINISHED), run(Flow.REFINE, RunStatus.FINISHED)],
    ],
)
def test_the_kickoff_is_not_done_without_a_finished_generate_run(runs):
    backlog = Backlog("b1", "Write the stories", "Context", runs=runs, product_goal="Students follow their courses.")
    assert not backlog.kickoff_done()
