import logging
from collections.abc import Callable
from uuid import uuid4

from agent_flow.application.ports import (
    BacklogRepository,
    StoriesReviewed,
    StoryStep,
    StoryTracker,
    StoryWorkflow,
    WaitingForAnswer,
)
from agent_flow.domain.backlog import Backlog, BacklogExists, NoBacklog
from agent_flow.domain.story import APPROVED, format_story, reopen
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun

logger = logging.getLogger(__name__)

Job = Callable[[], None]


class UserStories:
    """Write the user stories of a backlog with the human: generate them, add one or refine one.

    The group has one backlog with one open run at a time, so each call acts on the current run.
    Each step of the run (until a question or the end) runs in the background: the calls that start
    a step return the run as running, and its new status is saved when the step ends.
    """

    def __init__(
        self,
        backlogs: BacklogRepository,
        workflow: StoryWorkflow,
        tracker: StoryTracker,
        machine: str,
        run_in_background: Callable[[Job], None],
    ):
        self.backlogs = backlogs
        self.workflow = workflow
        self.tracker = tracker
        self.machine = machine
        self.run_in_background = run_in_background

    def generate(self, instruction: str, context: str) -> StoryRun:
        if self.backlogs.get() is not None:
            raise BacklogExists()
        backlog = Backlog(str(uuid4()), instruction, context)
        run = backlog.start_run(str(uuid4()), Flow.GENERATE, self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.generate(run.id, backlog))

    def add(self, request: str) -> StoryRun:
        backlog = self.backlog()
        run = backlog.start_run(str(uuid4()), Flow.ADD, self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.add(run.id, backlog, request))

    def refine(self, story_id: str, feedback: str) -> StoryRun:
        backlog = self.backlog()
        story = reopen(backlog.story(story_id), feedback)
        run = backlog.start_run(str(uuid4()), Flow.REFINE, self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.refine(run.id, backlog, story))

    def answer(self, reply: str) -> StoryRun:
        backlog = self.backlog()
        run = backlog.current_run()
        run.answer(self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.answer(run.id, reply))

    def retry(self) -> StoryRun:
        """Repeat the step that was cut."""
        backlog = self.backlog()
        run = backlog.current_run()
        run.retry(self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.retry(run.id))

    def abandon(self) -> StoryRun:
        """Close the open run without saving its stories, so the backlog can start another one."""
        backlog = self.backlog()
        run = backlog.current_run()
        run.abandon(self.machine)
        self.backlogs.save(backlog)
        return run

    def backlog(self) -> Backlog:
        backlog = self.backlogs.get()
        if backlog is None:
            raise NoBacklog()
        return backlog

    def current_run(self) -> StoryRun:
        return self.backlog().current_run()

    def recover(self) -> None:
        """Stop the step that was running on this machine when the previous process died."""
        backlog = self.backlogs.get()
        if backlog is None or not backlog.runs:
            return
        run = backlog.current_run()
        if run.status == RunStatus.RUNNING and run.machine == self.machine:
            run.stop()
            self.backlogs.save(backlog)

    def _run_step(self, run: StoryRun, workflow_step: Callable[[], StoryStep]) -> StoryRun:
        self.run_in_background(lambda: self._save_step_result(workflow_step))
        return run

    def _save_step_result(self, workflow_step: Callable[[], StoryStep]) -> None:
        try:
            step = workflow_step()
        except Exception:
            logger.exception("The step of the story run failed")
            step = None

        backlog = self.backlog()
        run = backlog.current_run()
        match step:
            case WaitingForAnswer(question):
                run.wait_for_answer(question)
                self.backlogs.save(backlog)
            case StoriesReviewed():
                self._save(backlog, run, step)
            case None:
                run.stop()
                self.backlogs.save(backlog)

    def _save(self, backlog: Backlog, run: StoryRun, reviewed: StoriesReviewed) -> None:
        """Save the reviewed stories, send the approved ones to the tracker, and only then finish the run.

        The run stays running meanwhile, so nobody starts another run on a backlog that is still being saved.
        The stories are saved only once: a retry after a cut only sends the stories still to track.
        The backlog is saved after each tracker call, so it never loses a tracker key already created.
        """
        if not run.stories_saved():
            self._save_stories(backlog, run, reviewed)
        for story_id in list(run.to_track):
            run.tracked(story_id, self._track(backlog, story_id))
            self.backlogs.save(backlog)
        run.finish()
        self.backlogs.save(backlog)

    def _save_stories(self, backlog: Backlog, run: StoryRun, reviewed: StoriesReviewed) -> None:
        """Put the reviewed stories in the backlog and leave in the run the ones to send to the tracker.

        Approved stories that a previous tracker error left out are sent too.
        """
        backlog.context = reviewed.context
        kept, lines = [], []
        for story in reviewed.new_stories:
            kept.append(backlog.add(story)["id"])
        for story in reviewed.refined_stories:
            if backlog.apply_refinement(story):
                kept.append(story["id"])
            else:
                lines.append(f"{story['id']}: refinement {story['status']}, the previous version stays")
        left_out = [story["id"] for story in backlog.untracked() if story["id"] not in kept]
        run.save_stories(kept + left_out, "\n".join(lines))
        self.backlogs.save(backlog)

    def _track(self, backlog: Backlog, story_id: str) -> str:
        """Create or update the story in the tracker if it is approved. Return a line for the summary.

        A tracker error only goes to the summary: the story stays in the backlog, and a new one
        is sent again on the next save.
        """
        story = backlog.story(story_id)
        if story["status"] != APPROVED:
            return f"{story_id}: {story['status']} (tracker not changed)"
        try:
            if story["tracker_key"]:
                self.tracker.update_story(story["tracker_key"], story["i_want"], format_story(story))
                return f"{story_id}: updated {story['tracker_key']}"
            key = self.tracker.create_story(story["i_want"], format_story(story))
        except Exception as error:
            logger.exception("The tracker failed with %s", story_id)
            return f"{story_id}: the tracker failed ({error})"
        backlog.mark_tracked(story_id, key)
        return f"{story_id}: saved as {key}"
