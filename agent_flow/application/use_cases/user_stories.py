from collections.abc import Callable
from dataclasses import dataclass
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


class StoryRunFailed(Exception):
    """The run stopped in the middle (for example, the model failed). Continue it with retry(run_id)."""

    def __init__(self, run_id: str):
        super().__init__(f"The run {run_id} stopped before it ended")
        self.run_id = run_id


@dataclass
class StoriesSaved:
    backlog_id: str
    summary: str


@dataclass
class StoryRun:
    """A conversation with the human about the stories: it waits for an answer or the stories are saved."""

    id: str
    step: WaitingForAnswer | StoriesSaved


class UserStories:
    """Write the user stories of a backlog with the human: generate them, add one or refine one."""

    def __init__(self, backlogs: BacklogRepository, workflow: StoryWorkflow, tracker: StoryTracker):
        self.backlogs = backlogs
        self.workflow = workflow
        self.tracker = tracker

    def generate(self, instruction: str, context: str) -> StoryRun:
        backlog = Backlog(str(uuid4()), instruction, context)
        self.backlogs.save(backlog)
        run_id = str(uuid4())
        return self._run(run_id, lambda: self.workflow.generate(run_id, backlog))

    def add(self, backlog_id: str, request: str) -> StoryRun:
        backlog = self.backlogs.get(backlog_id)
        run_id = str(uuid4())
        return self._run(run_id, lambda: self.workflow.add(run_id, backlog, request))

    def refine(self, backlog_id: str, story_id: str, feedback: str) -> StoryRun:
        backlog = self.backlogs.get(backlog_id)
        story = reopen(backlog.story(story_id), feedback)
        run_id = str(uuid4())
        return self._run(run_id, lambda: self.workflow.refine(run_id, backlog, story))

    def answer(self, run_id: str, reply: str) -> StoryRun:
        return self._run(run_id, lambda: self.workflow.answer(run_id, reply))

    def retry(self, run_id: str) -> StoryRun:
        """Continue a run that stopped in the middle, or show again the question it is waiting for."""
        return self._run(run_id, lambda: self.workflow.retry(run_id))

    def _run(self, run_id: str, workflow_step: Callable[[], StoryStep]) -> StoryRun:
        try:
            step = workflow_step()
        except Exception as error:
            raise StoryRunFailed(run_id) from error
        if isinstance(step, WaitingForAnswer):
            return StoryRun(run_id, step)
        return StoryRun(run_id, self._save(step))

    def _save(self, reviewed: StoriesReviewed) -> StoriesSaved:
        """Save the reviewed stories in the backlog, then the approved ones in the tracker.

        The backlog is saved first, so a tracker error never loses the human's review,
        and again after each story, so it never loses a tracker key already created.
        Approved stories that a previous tracker error left out are sent too.
        """
        backlog = self.backlogs.get(reviewed.backlog_id)
        backlog.context = reviewed.context
        kept, lines = [], []
        for story in reviewed.new_stories:
            kept.append(backlog.add(story)["id"])
        for story in reviewed.refined_stories:
            if backlog.apply_refinement(story):
                kept.append(story["id"])
            else:
                lines.append(f"{story['id']}: refinement {story['status']}, the previous version stays")
        self.backlogs.save(backlog)

        left_out = [story["id"] for story in backlog.untracked() if story["id"] not in kept]
        for story_id in kept + left_out:
            lines.append(self._track(backlog, story_id))
            self.backlogs.save(backlog)
        return StoriesSaved(backlog.id, "\n".join(lines))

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
