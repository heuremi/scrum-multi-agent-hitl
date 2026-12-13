import logging
from collections.abc import Callable
from uuid import uuid4

from agent_flow.application.ports import (
    BacklogRepository,
    StoriesReviewed,
    StoryStep,
    StoryWorkflow,
    WaitingForAnswer,
)
from agent_flow.domain.backlog import Backlog, NoBacklog, NoKickoff
from agent_flow.domain.metrics.backlog import BacklogMetrics, backlog_metrics
from agent_flow.domain.question import Reply
from agent_flow.domain.records import Record
from agent_flow.domain.story import APPROVED, reopen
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
        machine: str,
        run_in_background: Callable[[Job], None],
    ):
        self.backlogs = backlogs
        self.workflow = workflow
        self.machine = machine
        self.run_in_background = run_in_background

    def generate(self, instruction: str, context: str) -> StoryRun:
        backlog = self.backlogs.get()
        if backlog is None:
            backlog = Backlog(str(uuid4()), instruction, context)
        else:
            backlog.generate_again(instruction, context)
        run = backlog.start_run(str(uuid4()), Flow.GENERATE, self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.generate(run.id, backlog))

    def add(self, request: str) -> StoryRun:
        backlog = self.backlog()
        if not backlog.kickoff_done():
            raise NoKickoff("adding a story")
        run = backlog.start_run(str(uuid4()), Flow.ADD, self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.add(run.id, backlog, request))

    def refine(self, story_id: str, feedback: str) -> StoryRun:
        backlog = self.backlog()
        story = reopen(backlog.story(story_id), feedback)
        run = backlog.start_run(str(uuid4()), Flow.REFINE, self.machine)
        self.backlogs.save(backlog)
        return self._run_step(run, lambda: self.workflow.refine(run.id, backlog, story))

    def answer(self, reply: Reply) -> StoryRun:
        backlog = self.backlog()
        run = backlog.current_run()
        run.answer(self.machine, reply)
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

    def records(self) -> list[Record]:
        """The records of every finished run, in order, each with its run and its flow (as the workflow); for metrics."""
        return [
            {**record, "workflow": run.flow.value, "run": run.id}
            for run in self.backlog().finished_runs()
            for record in self.workflow.records(run.id)
        ]

    def metrics(self) -> BacklogMetrics:
        return backlog_metrics(self.records())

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
            case WaitingForAnswer(question, questions):
                run.wait_for_answer(question, questions)
                self.backlogs.save(backlog)
            case StoriesReviewed():
                self._save(backlog, run, step)
            case None:
                run.stop()
                self.backlogs.save(backlog)

    def _save(self, backlog: Backlog, run: StoryRun, reviewed: StoriesReviewed) -> None:
        """Save the reviewed stories with the keys the Product Owner published, and only then finish the run.

        The stories are saved only once: a retry after a cut only records the keys still to record.
        """
        if not run.stories_saved():
            self._save_stories(backlog, run, reviewed)
        for story_id in list(run.to_track):
            run.tracked(story_id, self._track(backlog, story_id, reviewed.published))
        run.finish()
        self.backlogs.save(backlog)

    def _save_stories(self, backlog: Backlog, run: StoryRun, reviewed: StoriesReviewed) -> None:
        """Put the reviewed stories in the backlog and leave in the run the ones whose key to record.

        Approved stories that a previous run left without a key are recorded too.
        """
        backlog.context = reviewed.context
        backlog.product_goal = reviewed.product_goal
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

    def _track(self, backlog: Backlog, story_id: str, published: dict[str, str]) -> str:
        """Record the key the story got in the story tracker. Return a line for the summary.

        An approved story the Product Owner did not publish stays without a key, and the next run publishes it.
        """
        story = backlog.story(story_id)
        if story["status"] != APPROVED:
            return f"{story_id}: {story['status']} (tracker not changed)"
        if not published.get(story_id):
            return f"{story_id}: not published in the tracker; the next run publishes it"
        if story["tracker_key"]:
            return f"{story_id}: updated {story['tracker_key']}"
        backlog.mark_tracked(story_id, published[story_id])
        return f"{story_id}: saved as {published[story_id]}"
