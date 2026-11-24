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
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import APPROVED, format_story, reopen
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun


class StoryRunFailed(Exception):
    """The run of the backlog stopped in the middle (for example, the model failed). Continue it with resume."""

    def __init__(self, backlog_id: str):
        super().__init__(f"The run of backlog {backlog_id} stopped before it ended")
        self.backlog_id = backlog_id


class UserStories:
    """Write the user stories of a backlog with the human: generate them, add one or refine one.

    A backlog has one open run at a time, so each call names the backlog and acts on its current run.
    """

    def __init__(self, backlogs: BacklogRepository, workflow: StoryWorkflow, tracker: StoryTracker):
        self.backlogs = backlogs
        self.workflow = workflow
        self.tracker = tracker

    def generate(self, instruction: str, context: str) -> StoryRun:
        backlog = Backlog(str(uuid4()), instruction, context)
        run = backlog.start_run(str(uuid4()), Flow.GENERATE)
        self.backlogs.save(backlog)
        return self._run(backlog.id, lambda: self.workflow.generate(run.id, backlog))

    def add(self, backlog_id: str, request: str) -> StoryRun:
        backlog = self.backlogs.get(backlog_id)
        run = backlog.start_run(str(uuid4()), Flow.ADD)
        self.backlogs.save(backlog)
        return self._run(backlog_id, lambda: self.workflow.add(run.id, backlog, request))

    def refine(self, backlog_id: str, story_id: str, feedback: str) -> StoryRun:
        backlog = self.backlogs.get(backlog_id)
        story = reopen(backlog.story(story_id), feedback)
        run = backlog.start_run(str(uuid4()), Flow.REFINE)
        self.backlogs.save(backlog)
        return self._run(backlog_id, lambda: self.workflow.refine(run.id, backlog, story))

    def answer(self, backlog_id: str, reply: str) -> StoryRun:
        backlog = self.backlogs.get(backlog_id)
        run = backlog.current_run()
        run.answer()
        self.backlogs.save(backlog)
        return self._run(backlog_id, lambda: self.workflow.answer(run.id, reply))

    def resume(self, backlog_id: str) -> StoryRun:
        """Continue the run that was cut. A run waiting for an answer only shows its question again."""
        backlog = self.backlogs.get(backlog_id)
        run = backlog.current_run()
        if run.status == RunStatus.WAITING:
            return run
        run.retry()
        self.backlogs.save(backlog)
        return self._run(backlog_id, lambda: self.workflow.retry(run.id))

    def abandon(self, backlog_id: str) -> StoryRun:
        """Close the open run without saving its stories, so the backlog can start another one."""
        backlog = self.backlogs.get(backlog_id)
        run = backlog.current_run()
        run.abandon()
        self.backlogs.save(backlog)
        return run

    def backlog(self, backlog_id: str) -> Backlog:
        return self.backlogs.get(backlog_id)

    def _run(self, backlog_id: str, workflow_step: Callable[[], StoryStep]) -> StoryRun:
        try:
            step = workflow_step()
        except Exception as error:
            self._stop(backlog_id)
            raise StoryRunFailed(backlog_id) from error

        backlog = self.backlogs.get(backlog_id)
        run = backlog.current_run()
        if isinstance(step, WaitingForAnswer):
            run.wait_for_answer(step.question)
            self.backlogs.save(backlog)
            return run
        self._save(backlog, run, step)
        return run

    def _stop(self, backlog_id: str) -> None:
        backlog = self.backlogs.get(backlog_id)
        backlog.current_run().stop()
        self.backlogs.save(backlog)

    def _save(self, backlog: Backlog, run: StoryRun, reviewed: StoriesReviewed) -> None:
        """Save the reviewed stories and finish the run, then send the approved stories to the tracker.

        The stories and the finished run are saved together, so a run never finishes without its stories
        and its stories are never saved twice. The backlog is saved again after each tracker call,
        so it never loses a tracker key already created. Approved stories that a previous tracker
        error left out are sent too.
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
        run.finish("\n".join(lines))
        self.backlogs.save(backlog)

        left_out = [story["id"] for story in backlog.untracked() if story["id"] not in kept]
        for story_id in kept + left_out:
            lines.append(self._track(backlog, story_id))
            run.finish("\n".join(lines))
            self.backlogs.save(backlog)

    def _track(self, backlog: Backlog, story_id: str) -> str:
        """Create or update the story in the tracker if it is approved. Return a line for the summary."""
        story = backlog.story(story_id)
        if story["status"] != APPROVED:
            return f"{story_id}: {story['status']} (tracker not changed)"
        if story["tracker_key"]:
            self.tracker.update_story(story["tracker_key"], story["i_want"], format_story(story))
            return f"{story_id}: updated {story['tracker_key']}"
        key = self.tracker.create_story(story["i_want"], format_story(story))
        backlog.mark_tracked(story_id, key)
        return f"{story_id}: saved as {key}"
