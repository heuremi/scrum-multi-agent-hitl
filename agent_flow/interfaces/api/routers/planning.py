from typing import Any

from fastapi import APIRouter

from agent_flow.interfaces.api.dependencies import SprintPlanningDep
from agent_flow.interfaces.api.schemas.answers import AnswerRequest
from agent_flow.interfaces.api.schemas.planning import (
    PlanningMetricsResponse,
    PlanningResponse,
    SprintResponse,
    StartPlanningRequest,
)

router = APIRouter(prefix="/sprint", tags=["sprint planning"])


@router.get("", response_model=SprintResponse)
def current_sprint(service: SprintPlanningDep):
    """The current sprint, the tasks of each story once published, the pending tasks, and its current planning."""
    sprint = service.current_sprint()
    return SprintResponse.from_sprint(sprint, service.machine, service.pending_tasks(sprint))


@router.post("/planning", status_code=202, response_model=PlanningResponse)
def start_planning(body: StartPlanningRequest, service: SprintPlanningDep):
    """Plan the current sprint, or the next one if it is already planned; the first step runs in the background."""
    return PlanningResponse.from_planning(service.start(body.capacity, body.weeks), service.machine)


@router.get("/planning", response_model=PlanningResponse)
def current_planning(service: SprintPlanningDep):
    return PlanningResponse.from_planning(service.current(), service.machine)


@router.post("/planning/answer", status_code=202, response_model=PlanningResponse)
def answer(body: AnswerRequest, service: SprintPlanningDep):
    return PlanningResponse.from_planning(service.answer(body.reply()), service.machine)


@router.post("/planning/retry", status_code=202, response_model=PlanningResponse)
def retry(service: SprintPlanningDep):
    """Repeat the step that was cut; once publishing started, it goes on where it stopped."""
    return PlanningResponse.from_planning(service.retry(), service.machine)


@router.post("/planning/abandon", response_model=PlanningResponse)
def abandon(service: SprintPlanningDep):
    """Close the planning without finishing it, so the sprint can start another one."""
    return PlanningResponse.from_planning(service.abandon(), service.machine)


@router.get("/planning/records", response_model=list[dict[str, Any]])
def records(service: SprintPlanningDep, sprint: int | None = None):
    """Records of the last finished planning of a sprint (the current one by default), for metrics."""
    return service.records(sprint)


@router.get("/planning/metrics", response_model=PlanningMetricsResponse)
def metrics(service: SprintPlanningDep, sprint: int | None = None):
    """Metrics of the last finished planning of a sprint (the current one by default)."""
    return PlanningMetricsResponse.model_validate(service.metrics(sprint))
