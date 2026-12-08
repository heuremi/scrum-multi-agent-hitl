import asyncio
from collections.abc import AsyncIterable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse, ServerSentEvent

from agent_flow.domain.development import Development, Status
from agent_flow.interfaces.api.dependencies import TaskDevelopmentDep
from agent_flow.interfaces.api.schemas.answers import AnswerRequest
from agent_flow.interfaces.api.schemas.tasks import (
    DevelopmentEventResponse,
    DevelopmentResponse,
    SprintInProgressResponse,
    TaskMetricsResponse,
    TaskResponse,
    TaskSummaryResponse,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])

EVENTS_POLL_SECONDS = 0.5


def existing_development(key: str, service: TaskDevelopmentDep) -> Development:
    """Fails with its status code before a stream starts."""
    return service.current(key)


@router.get("", response_model=list[TaskResponse])
def list_tasks(service: TaskDevelopmentDep):
    """Tasks with at least one development, each with its current development."""
    return [TaskResponse.from_task(task, service.machine) for task in service.list_tasks()]


@router.get("/metrics", response_model=TaskSummaryResponse)
def metrics_summary(service: TaskDevelopmentDep):
    """Metrics of every task with a finished development."""
    return TaskSummaryResponse.model_validate(service.metrics_summary())


@router.get("/sprint", response_model=SprintInProgressResponse)
def sprint_in_progress(service: TaskDevelopmentDep):
    """The last planned sprint, whose tasks can be developed."""
    return SprintInProgressResponse.from_sprint(service.sprint_in_progress())


@router.get("/{key}/metrics", response_model=TaskMetricsResponse)
def metrics(key: str, service: TaskDevelopmentDep):
    """Metrics of a task, summed over its finished developments."""
    return TaskMetricsResponse.model_validate(service.metrics(key))


@router.get("/{key}/development", response_model=DevelopmentResponse)
def current_development(key: str, service: TaskDevelopmentDep):
    return DevelopmentResponse.from_development(service.current(key), service.machine)


@router.post("/{key}/development", status_code=202, response_model=DevelopmentResponse)
def start_development(key: str, service: TaskDevelopmentDep):
    """Start a development; its first step runs in the background."""
    return DevelopmentResponse.from_development(service.start(key), service.machine)


@router.post("/{key}/development/answer", status_code=202, response_model=DevelopmentResponse)
def answer(key: str, body: AnswerRequest, service: TaskDevelopmentDep):
    return DevelopmentResponse.from_development(service.answer(key, body.reply()), service.machine)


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


@router.get("/{key}/development/events", response_class=EventSourceResponse)
async def events(
    development: Annotated[Development, Depends(existing_development)],
    service: TaskDevelopmentDep,
    last_event_id: Annotated[int | None, Header()] = None,
) -> AsyncIterable[ServerSentEvent]:
    """The history of the development: the events so far, then the new ones until the step ends with an "end" event."""
    position = 0 if last_event_id is None else last_event_id + 1
    key = development.task_key
    while True:
        # The status is read before the events, so the last events of a step are sent before "end".
        development = await run_in_threadpool(service.current, key)
        for event in await run_in_threadpool(service.events, key, position):
            yield ServerSentEvent(data=DevelopmentEventResponse.from_event(event), id=str(position))
            position += 1
        if development.status != Status.RUNNING:
            yield ServerSentEvent(event="end", data={"status": development.status})
            return
        await asyncio.sleep(EVENTS_POLL_SECONDS)
