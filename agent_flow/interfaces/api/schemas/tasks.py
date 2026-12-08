from pydantic import BaseModel, ConfigDict

from agent_flow.domain.development import Development, DevelopmentEvent, EventKind, Stage, Status
from agent_flow.domain.question import Question
from agent_flow.domain.sprint import Sprint
from agent_flow.domain.task import Task


class DevelopmentResponse(BaseModel):
    id: str
    task_key: str
    status: Status
    stage: Stage | None  # where the flow is, also while the developer agent runs
    question: str | None
    questions: list[Question]
    outcome: str | None
    summary: str | None
    pull_request: str | None  # the address of the pull request the development opened
    mine: bool  # started on this machine, so it can be answered, retried or abandoned here

    @classmethod
    def from_development(cls, development: Development, machine: str) -> "DevelopmentResponse":
        return cls(
            id=development.id,
            task_key=development.task_key,
            status=development.status,
            stage=development.stage,
            question=development.question,
            questions=development.questions,
            outcome=development.outcome,
            summary=development.summary,
            pull_request=development.pull_request,
            mine=development.machine == machine,
        )


class TaskResponse(BaseModel):
    key: str
    done: bool
    development: DevelopmentResponse  # the current one

    @classmethod
    def from_task(cls, task: Task, machine: str) -> "TaskResponse":
        development = DevelopmentResponse.from_development(task.current_development(), machine)
        return cls(key=task.key, done=task.is_done(), development=development)


class SprintInProgressResponse(BaseModel):
    number: int | None
    tasks: list[str]

    @classmethod
    def from_sprint(cls, sprint: Sprint | None) -> "SprintInProgressResponse":
        if sprint is None:
            return cls(number=None, tasks=[])
        return cls(number=sprint.number, tasks=sprint.task_keys())


class TaskMetricsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    developments: int
    tokens: dict[str, int]
    total_tokens: int
    duration_s: float
    human_clarifications: int
    human_revision_cost: int
    plan_approved: bool | None
    code_approved: bool | None
    rework_ratio: float | None
    files_changed_by_commands: int


class TaskSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tasks: int
    developments: int
    plans_reviewed: int
    unapproved_plan_rate: float | None
    code_reviewed: int
    code_acceptance_rate: float | None
    tokens: dict[str, int]
    total_tokens: int
    duration_s: float
    human_clarifications: int


class DevelopmentEventResponse(BaseModel):
    kind: EventKind
    title: str  # one line
    detail: str

    @classmethod
    def from_event(cls, event: DevelopmentEvent) -> "DevelopmentEventResponse":
        return cls(kind=event.kind, title=event.title, detail=event.detail)
