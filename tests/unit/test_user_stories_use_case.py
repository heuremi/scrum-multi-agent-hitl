import pytest

from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog, BacklogExists, NoBacklog, NoKickoff, RunInProgress, StoryNotFound
from agent_flow.domain.question import InvalidReply
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, PENDING, REJECTED, new_story
from agent_flow.domain.story_run import Flow, RunStatus, StoriesAlreadySaved, StoryRun, WrongRunStatus
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from tests.fakes import QUESTION, FakeStoryWorkflow, reviewed, waiting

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
    backlogs = backlogs or MemoryBacklogRepository()
    return UserStories(backlogs, workflow, MACHINE, run_now), workflow, backlogs


def run_now(job):
    job()


def current(backlogs):
    return backlogs.get().current_run()


def saved_backlog(*stories):
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", list(stories)))
    return backlogs


def kickoff_run():
    """The generate run that finished: with it, the kickoff is done."""
    return StoryRun("g1", "b1", Flow.GENERATE, MACHINE, status=RunStatus.FINISHED)


def kicked_off_backlog(*stories):
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", list(stories), runs=[kickoff_run()]))
    return backlogs


def test_generate_starts_a_run_on_an_empty_backlog():
    stories, workflow, backlogs = service(waiting())

    run = stories.generate("Write the stories", "Context")

    _, run_id, backlog = workflow.calls[0]
    assert backlog.stories == []
    assert run_id == run.id
    assert run.flow == Flow.GENERATE
    assert backlogs.get().instruction == "Write the stories"


def test_a_question_leaves_the_run_waiting_and_the_answer_goes_to_the_same_run():
    stories, workflow, backlogs = service(waiting("Who uses it?"), reviewed())

    run = stories.generate("Write the stories", "Context")
    assert (current(backlogs).status, current(backlogs).question) == (RunStatus.WAITING, "Who uses it?")

    stories.answer("Students")

    assert workflow.calls[1] == ("answer", run.id, "Students")
    assert current(backlogs).status == RunStatus.FINISHED


def test_questions_with_options_keep_the_run_waiting_until_each_has_a_fitting_answer():
    stories, workflow, backlogs = service(waiting("The Product Owner asks:", [QUESTION]), reviewed())
    teachers = {"selected": ["Teachers"], "other": "", "unknown": False}

    run = stories.generate("Write the stories", "Context")
    assert current(backlogs).questions == [QUESTION]

    with pytest.raises(InvalidReply):
        stories.answer("Teachers")
    assert current(backlogs).status == RunStatus.WAITING

    stories.answer([teachers])

    assert workflow.calls[1] == ("answer", run.id, [teachers])
    assert current(backlogs).status == RunStatus.FINISHED


def test_a_call_returns_the_run_while_its_step_runs_in_the_background():
    jobs = []
    stories = UserStories(MemoryBacklogRepository(), FakeStoryWorkflow([waiting()]), MACHINE, jobs.append)

    run = stories.generate("Write the stories", "Context")

    assert run.status == RunStatus.RUNNING
    assert stories.current_run().status == RunStatus.RUNNING
    jobs[0]()
    assert stories.current_run().status == RunStatus.WAITING


def test_generate_saves_every_story_with_the_key_the_product_owner_published():
    stories, _, backlogs = service(
        reviewed(
            new=[story(1, status=APPROVED), story(2, status=REJECTED)],
            context="Context + answers",
            published={"US-1": "FAKE-1"},
            product_goal="Students follow their courses.",
        )
    )

    stories.generate("Write the stories", "Context")

    backlog = backlogs.get()
    assert backlog.context == "Context + answers"
    assert backlog.product_goal == "Students follow their courses."
    assert [(s["id"], s["status"], s["tracker_key"]) for s in backlog.stories] == [
        ("US-1", APPROVED, "FAKE-1"),
        ("US-2", REJECTED, ""),
    ]
    assert current(backlogs).summary == "US-1: saved as FAKE-1\nUS-2: rejected (tracker not changed)"
    assert backlog.current_run().status == RunStatus.FINISHED


def test_add_gives_the_next_id_to_the_new_story():
    stories, workflow, backlogs = service(
        reviewed(new=[story(1, status=APPROVED)]), backlogs=kicked_off_backlog(story(1), story(2))
    )

    stories.add("Students can log out")

    assert workflow.calls[0][3] == "Students can log out"
    assert [s["id"] for s in backlogs.get().stories] == ["US-1", "US-2", "US-3"]


def test_add_fails_before_the_backlog_is_generated():
    stories, *_ = service()
    with pytest.raises(NoBacklog):
        stories.add("Students can log out")


@pytest.mark.parametrize("kickoff", [None, RunStatus.WAITING, RunStatus.ABANDONED])
def test_add_waits_for_the_kickoff(kickoff):
    runs = [StoryRun("g1", "b1", Flow.GENERATE, MACHINE, status=kickoff)] if kickoff else []
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", [story(1)], runs=runs))
    stories, workflow, _ = service(backlogs=backlogs)

    with pytest.raises(NoKickoff):
        stories.add("Students can log out")

    assert workflow.calls == []
    assert len(backlogs.get().runs) == len(runs)


def test_the_backlog_is_generated_only_once():
    stories, workflow, _ = service(backlogs=saved_backlog())
    with pytest.raises(BacklogExists):
        stories.generate("Write the stories", "Context")
    assert workflow.calls == []


def test_a_backlog_whose_generate_was_abandoned_can_be_generated_again():
    stories, workflow, backlogs = service(waiting(), waiting())
    first = stories.generate("Write the stories", "Context")
    stories.abandon()

    second = stories.generate("Write the MVP stories", "New context")

    backlog = backlogs.get()
    assert (backlog.instruction, backlog.context) == ("Write the MVP stories", "New context")
    assert [run.id for run in backlog.runs] == [first.id, second.id]
    assert workflow.calls[1][2].id == workflow.calls[0][2].id


def test_a_backlog_cannot_be_generated_again_while_its_generate_is_open():
    stories, *_ = service(waiting())
    stories.generate("Write the stories", "Context")

    with pytest.raises(RunInProgress):
        stories.generate("Write the stories", "Context")


def test_a_backlog_cannot_be_generated_again_after_a_run_finished():
    stories, *_ = service(reviewed(new=[story(1, status=APPROVED)]))
    stories.generate("Write the stories", "Context")

    with pytest.raises(BacklogExists):
        stories.generate("Write the stories", "Context")


def test_a_backlog_has_one_open_run_at_a_time():
    stories, *_ = service(waiting(), backlogs=kicked_off_backlog(story(1)))
    stories.add("log out")

    with pytest.raises(RunInProgress):
        stories.refine("US-1", "Add SSO")


def test_an_abandoned_run_lets_the_backlog_start_another():
    stories, _, backlogs = service(waiting(), waiting(), backlogs=kicked_off_backlog(story(1)))
    stories.add("log out")

    assert stories.abandon().status == RunStatus.ABANDONED
    stories.refine("US-1", "Add SSO")
    assert (current(backlogs).flow, current(backlogs).status) == (Flow.REFINE, RunStatus.WAITING)


def test_refine_sends_the_story_reopened_with_the_feedback():
    stories, workflow, _ = service(waiting(), backlogs=saved_backlog(story(1, status=APPROVED)))

    stories.refine("US-1", "Add SSO")

    sent = workflow.calls[0][3]
    assert sent["status"] == PENDING
    assert sent["feedback_history"] == ["Add SSO"]


def test_refine_of_an_unknown_story_starts_no_run():
    stories, _, backlogs = service(backlogs=saved_backlog(story(1)))

    with pytest.raises(StoryNotFound):
        stories.refine("US-9", "Add SSO")
    assert backlogs.get().runs == []


def test_an_approved_refinement_keeps_the_key_of_the_updated_issue():
    stories, _, backlogs = service(
        reviewed(
            refined=[story(1, status=APPROVED, tracker_key="SCRUM-7", i_want="to log in with SSO")],
            published={"US-1": "SCRUM-7"},
        ),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="SCRUM-7")),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["i_want"] == "to log in with SSO"
    assert backlogs.get().story("US-1")["tracker_key"] == "SCRUM-7"
    assert current(backlogs).summary == "US-1: updated SCRUM-7"


def test_an_approved_refinement_of_an_untracked_story_gets_its_new_key():
    stories, _, backlogs = service(
        reviewed(refined=[story(1, status=APPROVED)], published={"US-1": "FAKE-1"}),
        backlogs=saved_backlog(story(1, status=REJECTED)),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["tracker_key"] == "FAKE-1"
    assert current(backlogs).summary == "US-1: saved as FAKE-1"


def test_a_rejected_refinement_keeps_the_previous_version():
    stories, _, backlogs = service(
        reviewed(refined=[story(1, status=REJECTED, i_want="something else")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["i_want"] == "to log in"
    assert current(backlogs).summary == "US-1: refinement rejected, the previous version stays"


def test_a_refinement_that_needs_human_validation_keeps_the_approved_version():
    stories, _, backlogs = service(
        reviewed(refined=[story(1, status=NEEDS_HUMAN_VALIDATION, tracker_key="MOCK-7", i_want="something else")]),
        backlogs=saved_backlog(story(1, status=APPROVED, tracker_key="MOCK-7")),
    )

    stories.refine("US-1", "Add SSO")

    assert backlogs.get().story("US-1")["status"] == APPROVED
    assert backlogs.get().story("US-1")["i_want"] == "to log in"
    assert current(backlogs).summary == "US-1: refinement needs_human_validation, the previous version stays"


def test_an_approved_story_left_unpublished_gets_its_key_in_a_later_run():
    backlogs = kicked_off_backlog(story(1))
    stories, *_ = service(reviewed(new=[story(2, status=APPROVED)]), backlogs=backlogs)

    stories.add("log out")

    assert backlogs.get().story("US-2")["status"] == APPROVED
    assert backlogs.get().story("US-2")["tracker_key"] == ""
    assert current(backlogs).status == RunStatus.FINISHED
    assert current(backlogs).summary == "US-2: not published in the tracker; the next run publishes it"

    stories, *_ = service(reviewed(new=[story(3, status=REJECTED)], published={"US-2": "FAKE-1"}), backlogs=backlogs)
    stories.add("log in with SSO")

    assert backlogs.get().story("US-2")["tracker_key"] == "FAKE-1"
    assert current(backlogs).summary.splitlines() == ["US-3: rejected (tracker not changed)", "US-2: saved as FAKE-1"]


def test_a_workflow_error_stops_the_run():
    stories, _, backlogs = service(RuntimeError("API down"), backlogs=kicked_off_backlog(story(1)))

    stories.add("log out")

    assert current(backlogs).status == RunStatus.STOPPED


def test_retry_continues_the_same_run():
    stories, workflow, backlogs = service(
        RuntimeError("API down"), reviewed(new=[story(1, status=APPROVED)]), backlogs=kicked_off_backlog()
    )
    stories.add("log out")

    run = stories.retry()

    assert workflow.calls[1] == ("retry", run.id)
    assert current(backlogs).status == RunStatus.FINISHED
    assert [s["id"] for s in backlogs.get().stories] == ["US-1"]


def test_a_waiting_run_cannot_be_retried():
    stories, workflow, _ = service(waiting("Who uses it?"), backlogs=kicked_off_backlog())
    stories.add("log out")

    with pytest.raises(WrongRunStatus):
        stories.retry()
    assert len(workflow.calls) == 1


def test_a_finished_run_cannot_be_retried_or_answered():
    stories, *_ = service(reviewed(), backlogs=kicked_off_backlog())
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
    stories, _, backlogs = service()
    stories.recover()
    assert backlogs.get() is None


def test_recover_does_nothing_on_a_backlog_without_runs():
    backlogs = saved_backlog()
    stories, *_ = service(backlogs=backlogs)
    stories.recover()
    assert backlogs.get().runs == []


class WorkflowThatTriesToAdd(FakeStoryWorkflow):
    """While the step runs, the Product Owner's publishing included, someone tries to start another run."""

    def __init__(self, steps):
        super().__init__(steps)
        self.user_stories = None
        self.errors = []

    def add(self, run_id, backlog, request):
        try:
            self.user_stories.add("another story")
        except RunInProgress as error:
            self.errors.append(error)
        return super().add(run_id, backlog, request)


def test_the_run_stays_running_while_its_step_publishes_the_stories():
    backlogs = kicked_off_backlog()
    workflow = WorkflowThatTriesToAdd([reviewed(new=[story(1, status=APPROVED)], published={"US-1": "FAKE-1"})])
    stories = UserStories(backlogs, workflow, MACHINE, run_now)
    workflow.user_stories = stories

    stories.add("log out")

    assert len(workflow.errors) == 1
    assert current(backlogs).summary == "US-1: saved as FAKE-1"
    assert [run.flow for run in backlogs.get().runs] == [Flow.GENERATE, Flow.ADD]


class ProcessDied(BaseException):
    """Not an Exception, so nothing catches it: like the program closing in the middle."""


class BacklogsThatDieAfterSavingTheStories(MemoryBacklogRepository):
    """The program closes right after the reviewed stories are saved, before the run finishes."""

    def __init__(self):
        super().__init__()
        self.die = True

    def save(self, backlog):
        super().save(backlog)
        if self.die and backlog.runs and backlog.runs[-1].stories_saved():
            self.die = False
            raise ProcessDied()


def test_a_retry_after_a_cut_while_saving_records_the_keys_without_saving_the_stories_twice():
    backlogs = BacklogsThatDieAfterSavingTheStories()
    backlogs.save(Backlog("b1", "Write the stories", "Context", [], runs=[kickoff_run()]))
    step = reviewed(new=[story(1, status=APPROVED)], published={"US-1": "FAKE-1"})
    stories, _, _ = service(step, step, backlogs=backlogs)
    with pytest.raises(ProcessDied):
        stories.add("log out")
    assert (current(backlogs).status, current(backlogs).to_track) == (RunStatus.RUNNING, ["US-1"])

    stories.recover()
    with pytest.raises(StoriesAlreadySaved):
        stories.abandon()
    stories.retry()

    assert [s["id"] for s in backlogs.get().stories] == ["US-1"]
    assert backlogs.get().story("US-1")["tracker_key"] == "FAKE-1"
    assert (current(backlogs).status, current(backlogs).summary) == (RunStatus.FINISHED, "US-1: saved as FAKE-1")


RECORD = {"kind": "agent_run", "at": "2026-11-28T10:00:00+00:00"}


def test_the_records_come_from_the_finished_runs_with_their_run_and_flow():
    stories, workflow, _ = service(reviewed(), reviewed(), waiting())
    workflow.recorded = [RECORD]

    generated = stories.generate("Write the stories", "Context")
    added = stories.add("Students can log out")
    stories.add("Students can reset the password")  # still waiting: left out

    assert stories.records() == [
        {**RECORD, "workflow": "generate", "run": generated.id},
        {**RECORD, "workflow": "add", "run": added.id},
    ]
