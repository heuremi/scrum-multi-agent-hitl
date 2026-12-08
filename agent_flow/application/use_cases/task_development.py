import logging
from collections.abc import Callable
from uuid import uuid4

from agent_flow.application.ports import (
    DevelopmentHistory,
    DevelopmentWorkflow,
    Finished,
    SprintRepository,
    StepResult,
    TaskRepository,
    WaitingForAnswer,
)
from agent_flow.domain.development import Development, DevelopmentEvent, EventKind, MachineBusy, Stage, Status, WrongStatus
from agent_flow.domain.metrics.development import TaskMetrics, TaskSummary, task_metrics, task_summary
from agent_flow.domain.question import Reply, answered, format_asked
from agent_flow.domain.records import Record
from agent_flow.domain.sprint import NoSprintPlanned, NotInSprint, Sprint, last_planned_number
from agent_flow.domain.task import Task, normalize_issue_key

logger = logging.getLogger(__name__)

Job = Callable[[], None]
Step = Callable[[Callable[[Stage], None]], StepResult]


class TaskDevelopment:
    """Develop tasks: one open development per task and per machine."""

    def __init__(
        self,
        tasks: TaskRepository,
        sprints: SprintRepository,
        workflow: DevelopmentWorkflow,
        history: DevelopmentHistory,
        machine: str,
        run_in_background: Callable[[Job], None],
    ):
        self.tasks = tasks
        self.sprints = sprints
        self.workflow = workflow
        self.history = history
        self.machine = machine
        self.run_in_background = run_in_background

    def start(self, key: str) -> Development:
        task = self._task(key)
        self._check_in_sprint(task.key)
        development = task.start_development(str(uuid4()), self.machine)
        if busy := self.tasks.open_development_on(self.machine):
            raise MachineBusy(busy.task_key)
        self.tasks.save(task)
        self._run_step(development, lambda on_stage: self.workflow.start(development.id, task.key, on_stage))
        return development

    def answer(self, key: str, reply: Reply) -> Development:
        task = self._task(key)
        development = task.current_development()
        asked = development.questions
        development.answer(self.machine, reply)
        self.tasks.save(task)
        text = reply if isinstance(reply, str) else format_asked(answered(asked, reply, ""))
        self._record(development.id, DevelopmentEvent(EventKind.ANSWER, "", text))
        self._run_step(development, lambda on_stage: self.workflow.answer(development.id, reply, on_stage))
        return development

    def retry(self, key: str) -> Development:
        task = self._task(key)
        development = task.current_development()
        development.retry(self.machine)
        self.tasks.save(task)
        self._record(development.id, DevelopmentEvent(EventKind.RETRY, ""))
        self._run_step(development, lambda on_stage: self.workflow.retry(development.id, on_stage))
        return development

    def abandon(self, key: str) -> Development:
        task = self._task(key)
        development = task.current_development()
        development.abandon(self.machine)
        self.tasks.save(task)
        return development

    def sprint_in_progress(self) -> Sprint | None:
        """The last sprint with a completed planning: its tasks are the ones to develop."""
        number = last_planned_number(self.sprints.current())
        return self.sprints.get(number) if number is not None else None

    def current(self, key: str) -> Development:
        return self._task(key).current_development()

    def list_tasks(self) -> list[Task]:
        return self.tasks.all()

    def records(self, key: str) -> list[Record]:
        development = self.current(key)
        if development.status != Status.FINISHED:
            raise WrongStatus(development.task_key, development.status)
        return self.workflow.records(development.id)

    def metrics(self, key: str) -> TaskMetrics:
        """The metrics of every finished development of a task, also while it is being developed again."""
        task = self._task(key)
        finished = task.finished_developments()
        if not finished:
            current = task.current_development()
            raise WrongStatus(current.task_key, current.status)
        return task_metrics(self._records(finished))

    def metrics_summary(self) -> TaskSummary:
        """Every task with a finished development counts once, with all its finished developments."""
        tasks = [task.finished_developments() for task in self.tasks.all()]
        return task_summary([task_metrics(self._records(finished)) for finished in tasks if finished])

    def events(self, key: str, start: int = 0) -> list[DevelopmentEvent]:
        """The history of the current development from position start on."""
        return self.history.events(self.current(key).id, start)

    def recover(self) -> None:
        """Stop the step that was running when the previous process died."""
        development = self.tasks.open_development_on(self.machine)
        if development and development.status == Status.RUNNING:
            task = self.tasks.get(development.task_key)
            task.current_development().stop()
            self.tasks.save(task)

    def _check_in_sprint(self, key: str) -> None:
        sprint = self.sprint_in_progress()
        if sprint is None:
            raise NoSprintPlanned()
        if key not in sprint.task_keys():
            raise NotInSprint(key, sprint.number)

    def _task(self, key: str) -> Task:
        return self.tasks.get(normalize_issue_key(key))

    def _records(self, developments: list[Development]) -> list[list[Record]]:
        return [self.workflow.records(development.id) for development in developments]

    def _run_step(self, development: Development, step: Step) -> None:
        self.history.follow(development.id)
        self.run_in_background(lambda: self._save_step_result(development.task_key, step))

    def _save_step_result(self, key: str, step: Step) -> None:
        try:
            result = step(lambda stage: self._enter(key, stage))
        except Exception:
            logger.exception("The step of %s failed", key)
            result = None

        task = self.tasks.get(key)
        development = task.current_development()
        match result:
            case WaitingForAnswer(question, questions):
                self._record(development.id, DevelopmentEvent(EventKind.QUESTION, "", question))
                development.wait_for_answer(question, questions)
            case Finished(outcome, summary):
                self._record(development.id, DevelopmentEvent(EventKind.RESULT, outcome, summary))
                development.finish(outcome, summary)
            case None:
                development.stop()
        if result is not None:
            development.pull_request = self._pull_request(development.id) or development.pull_request
        self.tasks.save(task)

    def _pull_request(self, development_id: str) -> str | None:
        """The address of the pull request the step left; None, with the failure logged, when it cannot be read."""
        try:
            return self.workflow.pull_request(development_id)
        except Exception:
            logger.exception("Could not read the pull request of development %s", development_id)
            return None

    def _enter(self, key: str, stage: Stage) -> None:
        """Save the stage that began; a failure is logged and the step goes on."""
        try:
            task = self.tasks.get(key)
            task.current_development().enter(stage)
            self.tasks.save(task)
        except Exception:
            logger.exception("Could not save the stage %s of %s", stage, key)

    def _record(self, development_id: str, event: DevelopmentEvent) -> None:
        try:
            self.history.add(development_id, event)
        except Exception:
            logger.exception("Could not save the %s of development %s in its history", event.kind, development_id)
