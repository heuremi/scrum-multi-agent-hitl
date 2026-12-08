from pydantic import BaseModel, ConfigDict

from agent_flow.domain.development import Status
from agent_flow.domain.planning import Planning
from agent_flow.domain.question import Question
from agent_flow.domain.sprint import Sprint


class PlanningResponse(BaseModel):
    id: str
    sprint_number: int
    capacity: int
    weeks: int
    status: Status
    question: str | None
    questions: list[Question]
    outcome: str | None
    summary: str | None
    mine: bool  # started on this machine

    @classmethod
    def from_planning(cls, planning: Planning, machine: str) -> "PlanningResponse":
        return cls(
            id=planning.id,
            sprint_number=planning.sprint_number,
            capacity=planning.capacity,
            weeks=planning.weeks,
            status=planning.status,
            question=planning.question,
            questions=planning.questions,
            outcome=planning.outcome,
            summary=planning.summary,
            mine=planning.machine == machine,
        )


class SprintResponse(BaseModel):
    """The current sprint with its current planning; a sprint is only saved once a planning starts."""

    number: int
    tracker_id: str | None
    sprint_backlog: dict[str, list[str]]
    pending_tasks: list[str]  # of the sprint en curso: the next sprint is planned once it is empty
    planning: PlanningResponse

    @classmethod
    def from_sprint(cls, sprint: Sprint, machine: str, pending_tasks: list[str]) -> "SprintResponse":
        return cls(
            number=sprint.number,
            tracker_id=sprint.tracker_id,
            sprint_backlog=sprint.sprint_backlog,
            pending_tasks=pending_tasks,
            planning=PlanningResponse.from_planning(sprint.current_planning(), machine),
        )


class StartPlanningRequest(BaseModel):
    """Plain ints: the domain checks they are positive (NotPositive), so the rule lives in one place."""

    capacity: int
    weeks: int


class AgentCostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tokens: dict[str, int]
    total_tokens: int
    duration_s: float


class StoryEstimateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    story: str
    proposed: float
    approved: float
    deviation: float


class StoryTaskReviewsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    story: str
    reviewed: int
    approved: int
    acceptance_rate: float | None


class PlanningMetricsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_owner: AgentCostResponse
    developer: AgentCostResponse
    human_clarifications: int
    sprint_goal_iterations: int | None
    sprint_goal_approved: bool | None
    candidates_iterations: int | None
    candidates_approved: bool | None
    selection_iterations: int | None
    selection_approved: bool | None
    task_proposals_reviewed: int
    task_acceptance_rate: float | None
    tasks_per_story: list[StoryTaskReviewsResponse]
    estimates: list[StoryEstimateResponse]
    estimation_deviation: float | None
    task_hours: list[StoryEstimateResponse]
    task_hours_deviation: float | None
