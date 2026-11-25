import logging
from collections.abc import Callable
from datetime import date
from uuid import uuid4

from agent_flow.application.ports import (
    Finished,
    PlanningWorkflow,
    ProductBacklog,
    SprintRepository,
    StepResult,
    StoryTracker,
    WaitingForAnswer,
)
from agent_flow.domain.development import Status
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.planning import Planning
from agent_flow.domain.records import Record
from agent_flow.domain.sprint import EmptyBacklog, NoPlanning, Sprint, sprint_dates, sprint_to_plan

logger = logging.getLogger(__name__)

Job = Callable[[], None]


class SprintPlanning:
    """Plan sprints: one open planning at a time; the approved plan is published to the story tracker."""

    def __init__(
        self,
        sprints: SprintRepository,
        product_backlog: ProductBacklog,
        tracker: StoryTracker,
        workflow: PlanningWorkflow,
        machine: str,
        run_in_background: Callable[[Job], None],
        today: Callable[[], date] = date.today,
    ):
        self.sprints = sprints
        self.product_backlog = product_backlog
        self.tracker = tracker
        self.workflow = workflow
        self.machine = machine
        self.run_in_background = run_in_background
        self.today = today

    def start(self, capacity: int, weeks: int) -> Planning:
        sprint = sprint_to_plan(self.sprints.current())
        planning = sprint.start_planning(str(uuid4()), self.machine, capacity, weeks)
        backlog = self.product_backlog.items()
        if not backlog:
            raise EmptyBacklog()
        self.sprints.save(sprint)
        self._run_step(lambda: self.workflow.start(planning.id, backlog, capacity))
        return planning

    def answer(self, answer: str) -> Planning:
        sprint, planning = self._current()
        planning.answer(self.machine)
        self.sprints.save(sprint)
        self._run_step(lambda: self.workflow.answer(planning.id, answer))
        return planning

    def retry(self) -> Planning:
        sprint, planning = self._current()
        planning.retry(self.machine)
        self.sprints.save(sprint)
        self._run_step(lambda: self.workflow.retry(planning.id))
        return planning

    def abandon(self) -> Planning:
        sprint = self.current_sprint()
        planning = sprint.abandon_planning(self.machine)
        self.sprints.save(sprint)
        return planning

    def current(self) -> Planning:
        return self._current()[1]

    def current_sprint(self) -> Sprint:
        sprint = self.sprints.current()
        if sprint is None:
            raise NoPlanning()
        return sprint

    def finished_planning(self, sprint_number: int | None = None) -> Planning:
        """The last finished planning of the sprint, the current one by default."""
        return self._sprint(sprint_number).last_finished_planning()

    def records(self, sprint_number: int | None = None) -> list[Record]:
        return self.workflow.records(self.finished_planning(sprint_number).id)

    def recover(self) -> None:
        """Stop the step that was running when the previous process died."""
        open_planning = self.sprints.open_planning_on(self.machine)
        if open_planning and open_planning.status == Status.RUNNING:
            sprint, planning = self._current()
            planning.stop()
            self.sprints.save(sprint)

    def _current(self) -> tuple[Sprint, Planning]:
        sprint = self.current_sprint()
        return sprint, sprint.current_planning()

    def _sprint(self, number: int | None) -> Sprint:
        if number is None:
            return self.current_sprint()
        sprint = self.sprints.get(number)
        if sprint is None:
            raise NoPlanning(number)
        return sprint

    def _run_step(self, step: Callable[[], StepResult]) -> None:
        self.run_in_background(lambda: self._save_step_result(step))

    def _save_step_result(self, step: Callable[[], StepResult]) -> None:
        try:
            result = step()
            if isinstance(result, Finished) and result.outcome == COMPLETED:
                result = Finished(result.outcome, result.summary + "\n\n" + self._publish())
        except Exception:
            logger.exception("The step of the sprint planning failed")
            result = None

        sprint, planning = self._current()
        match result:
            case WaitingForAnswer(question):
                planning.wait_for_answer(question)
            case Finished(outcome, summary):
                planning.finish(outcome, summary)
            case None:
                planning.stop()
        self.sprints.save(sprint)

    def _publish(self) -> str:
        """Publish the approved plan, skipping what an earlier try already saved as published."""
        sprint, planning = self._current()
        plan = self.workflow.sprint_plan(planning.id)
        if sprint.tracker_id is None:
            start, end = sprint_dates(self.today(), planning.weeks)
            sprint.tracker_id = self.tracker.create_sprint(f"Sprint {sprint.number}", plan["goal"], start, end)
            self.sprints.save(sprint)

        self.tracker.move_to_sprint(sprint.tracker_id, [story["key"] for story in plan["stories"]])
        for story in plan["stories"]:
            self.tracker.set_story_points(story["key"], story["story_points"])
            for task in story["tasks"][len(sprint.tasks_of(story["key"])) :]:
                sprint.add_task(story["key"], self.tracker.create_task(story["key"], task))
                self.sprints.save(sprint)

        tasks = sum(len(story["tasks"]) for story in plan["stories"])
        return f"Published as sprint {sprint.tracker_id} (stories: {len(plan['stories'])}, tasks: {tasks})."
