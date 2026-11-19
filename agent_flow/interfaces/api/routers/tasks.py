from typing import Any

from fastapi import APIRouter

from agent_flow.interfaces.api.dependencies import TaskDevelopmentDep
from agent_flow.interfaces.api.schemas.tasks import AnswerRequest, DevelopmentResponse, TaskResponse

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskResponse])
def list_tasks(service: TaskDevelopmentDep):
    """Tasks with at least one development, each with its current development."""
    return [TaskResponse.from_task(task, service.machine) for task in service.list_tasks()]


@router.get("/{key}/development", response_model=DevelopmentResponse)
def current_development(key: str, service: TaskDevelopmentDep):
    return DevelopmentResponse.from_development(service.current(key), service.machine)


@router.post("/{key}/development", status_code=202, response_model=DevelopmentResponse)
def start_development(key: str, service: TaskDevelopmentDep):
    """Start a development; its first step runs in the background."""
    return DevelopmentResponse.from_development(service.start(key), service.machine)


@router.post("/{key}/development/answer", status_code=202, response_model=DevelopmentResponse)
def answer(key: str, body: AnswerRequest, service: TaskDevelopmentDep):
    return DevelopmentResponse.from_development(service.answer(key, body.answer), service.machine)


@router.post("/{key}/development/retry", status_code=202, response_model=DevelopmentResponse)
def retry(key: str, service: TaskDevelopmentDep):
    """Repeat the step that was cut."""
    return DevelopmentResponse.from_development(service.retry(key), service.machine)


@router.post("/{key}/development/abandon", response_model=DevelopmentResponse)
def abandon(key: str, service: TaskDevelopmentDep):
    return DevelopmentResponse.from_development(service.abandon(key), service.machine)


@router.get("/{key}/development/records", response_model=list[dict[str, Any]])
def records(key: str, service: TaskDevelopmentDep):
    """Records of a finished development, for metrics."""
    return service.records(key)
