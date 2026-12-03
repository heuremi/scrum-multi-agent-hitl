from collections.abc import Callable
from datetime import date

from agent_flow.application.ports import DevelopmentWorkflow, PlanningWorkflow, SprintRepository, TaskRepository
from agent_flow.domain.metrics.burndown import SprintBurndownMetrics, sprint_burndown_metrics
from agent_flow.domain.records import Record
from agent_flow.domain.sprint import NoPlanning, NotPublished, Sprint


class SprintBurndown:
    """Follow a published sprint: the hours of its tasks that the completed developments burned, day by day."""

    def __init__(
        self,
        sprints: SprintRepository,
        planning_workflow: PlanningWorkflow,
        tasks: TaskRepository,
        development_workflow: DevelopmentWorkflow,
        today: Callable[[], date] = date.today,
    ):
        self.sprints = sprints
        self.planning_workflow = planning_workflow
        self.tasks = tasks
        self.development_workflow = development_workflow
        self.today = today

    def metrics(self, sprint_number: int | None = None) -> SprintBurndownMetrics:
        """The burndown of a sprint, the current one by default."""
        sprint = self._sprint(sprint_number)
        planning = sprint.published_planning()
        published = self.planning_workflow.publication(planning.id)
        if published is None:
            raise NotPublished(sprint.number)
        return sprint_burndown_metrics(
            self.planning_workflow.records(planning.id),
            self._development_records(sprint),
            published.start,
            published.end,
            self.today(),
        )

    def _development_records(self, sprint: Sprint) -> dict[str, list[Record]]:
        """The records of the completed development of each task of the sprint, by task key."""
        records = {}
        for keys in sprint.sprint_backlog.values():
            for key in keys:
                developments = self.tasks.get(key).developments
                completed = next((development for development in developments if development.is_completed()), None)
                if completed is not None:
                    records[key] = self.development_workflow.records(completed.id)
        return records

    def _sprint(self, number: int | None) -> Sprint:
        sprint = self.sprints.current() if number is None else self.sprints.get(number)
        if sprint is None:
            raise NoPlanning(number)
        return sprint
