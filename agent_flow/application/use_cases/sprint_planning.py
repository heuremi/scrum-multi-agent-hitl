import logging
from collections.abc import Callable
from datetime import date
from uuid import uuid4

from agent_flow.application.ports import (
    BacklogRepository,
    Finished,
    PlanningWorkflow,
    ProductBacklog,
    PublishedSprint,
    SprintRepository,
    StepResult,
    TaskRepository,
    WaitingForAnswer,
)
from agent_flow.domain.backlog import Backlog, NoKickoff
from agent_flow.domain.development import Status
from agent_flow.domain.metrics.planning import PlanningMetrics, planning_metrics
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.planning import Planning
from agent_flow.domain.question import Reply
from agent_flow.domain.records import Record
from agent_flow.domain.sprint import (
    EmptyBacklog,
    NoPlanning,
    Sprint,
    SprintNotFinished,
    last_planned_number,
    sprint_dates,
    sprint_to_plan,
)

logger = logging.getLogger(__name__)

Job = Callable[[], None]


class SprintPlanning:
    """Plan sprints: one open planning at a time; the Developer publishes the approved plan to the story tracker."""

    def __init__(
        self,
        sprints: SprintRepository,
        tasks: TaskRepository,
        product_backlog: ProductBacklog,
        backlogs: BacklogRepository,
        workflow: PlanningWorkflow,
        machine: str,
        run_in_background: Callable[[Job], None],
        today: Callable[[], date] = date.today,
    ):
        self.sprints = sprints
        self.tasks = tasks
        self.product_backlog = product_backlog
        self.backlogs = backlogs
        self.workflow = workflow
        self.machine = machine
        self.run_in_background = run_in_background
        self.today = today

    def start(self, capacity: int, weeks: int) -> Planning:
        product_goal = self._kicked_off_backlog().product_goal
        current = self.sprints.current()
        self._check_sprint_finished(current)
        sprint = sprint_to_plan(current)
        planning = sprint.start_planning(str(uuid4()), self.machine, capacity, weeks)
        backlog = self.product_backlog.items()
        if not backlog:
            raise EmptyBacklog()
        self.sprints.save(sprint)
        name = f"Sprint {sprint.number}"
        start, end = sprint_dates(self.today(), weeks)
        self._run_step(lambda: self.workflow.start(planning.id, backlog, capacity, name, start, end, product_goal))
        return planning

    def _kicked_off_backlog(self) -> Backlog:
        """The group's backlog; a sprint is planned only after the kickoff."""
        backlog = self.backlogs.get()
        if backlog is None or not backlog.kickoff_done():
            raise NoKickoff()
        return backlog

    def pending_tasks(self, current: Sprint | None) -> list[str]:
        """The tasks of the sprint in progress that are not completed yet, given the current sprint."""
        sprint = self._sprint_in_progress(current)
        if sprint is None:
            return []
        done = {task.key for task in self.tasks.all() if task.is_done()}
        return sprint.pending_tasks(done)

    def _check_sprint_finished(self, current: Sprint | None) -> None:
        """A new sprint is planned only once every task of the sprint in progress is completed."""
        if pending := self.pending_tasks(current):
            raise SprintNotFinished(last_planned_number(current), pending)

    def _sprint_in_progress(self, current: Sprint | None) -> Sprint | None:
        """The last sprint with a completed planning."""
        number = last_planned_number(current)
        if number is None:
            return None
        return current if current.number == number else self.sprints.get(number)

    def answer(self, reply: Reply) -> Planning:
        sprint, planning = self._current()
        planning.answer(self.machine, reply)
        self.sprints.save(sprint)
        self._run_step(lambda: self.workflow.answer(planning.id, reply))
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

    def metrics(self, sprint_number: int | None = None) -> PlanningMetrics:
        return planning_metrics(self.records(sprint_number))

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
        published = None
        try:
            result = step()
            if isinstance(result, Finished) and result.outcome == COMPLETED:
                published = self.workflow.publication(self.current().id)
        except Exception:
            logger.exception("The step of the sprint planning failed")
            result = None

        sprint, planning = self._current()
        match result:
            case WaitingForAnswer(question, questions):
                planning.wait_for_answer(question, questions)
            case Finished(outcome, summary):
                planning.finish(outcome, summary)
            case None:
                planning.stop()
        if published is not None:
            self._keep_publication(sprint, published)
        self.sprints.save(sprint)

    @staticmethod
    def _keep_publication(sprint: Sprint, published: PublishedSprint) -> None:
        """Link the sprint to what the Developer published, so its tasks can be developed."""
        sprint.tracker_id = published.sprint_id
        sprint.sprint_backlog = published.sprint_backlog
