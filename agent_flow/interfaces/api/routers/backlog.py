from typing import Any

from fastapi import APIRouter

from agent_flow.interfaces.api.dependencies import DocumentReaderDep, UserStoriesDep
from agent_flow.interfaces.api.schemas.answers import AnswerRequest
from agent_flow.interfaces.api.schemas.backlog import (
    AddStoryRequest,
    BacklogMetricsResponse,
    BacklogResponse,
    GenerateRequest,
    RefineStoryRequest,
    StoryRunResponse,
)

router = APIRouter(prefix="/backlog", tags=["backlog"])


@router.get("", response_model=BacklogResponse)
def get_backlog(service: UserStoriesDep):
    """The stories of the group's backlog and its current run."""
    return BacklogResponse.from_backlog(service.backlog(), service.machine)


@router.post("", status_code=202, response_model=StoryRunResponse)
def generate(body: GenerateRequest, service: UserStoriesDep, reader: DocumentReaderDep):
    """Create the backlog and write its stories (only once); the first step runs in the background."""
    content = body.document_bytes()
    context = reader.text(content) if content is not None else body.context
    return StoryRunResponse.from_run(service.generate(body.instruction, context), service.machine)


@router.post("/stories", status_code=202, response_model=StoryRunResponse)
def add_story(body: AddStoryRequest, service: UserStoriesDep):
    return StoryRunResponse.from_run(service.add(body.request), service.machine)


@router.post("/stories/{story_id}/refine", status_code=202, response_model=StoryRunResponse)
def refine_story(story_id: str, body: RefineStoryRequest, service: UserStoriesDep):
    return StoryRunResponse.from_run(service.refine(story_id, body.feedback), service.machine)


@router.get("/records", response_model=list[dict[str, Any]])
def records(service: UserStoriesDep):
    """Records of every finished run of the backlog, each with its run and its flow, for metrics."""
    return service.records()


@router.get("/metrics", response_model=BacklogMetricsResponse)
def metrics(service: UserStoriesDep):
    """Metrics of each flow of the stories, from every finished run."""
    return BacklogMetricsResponse.model_validate(service.metrics())


@router.get("/run", response_model=StoryRunResponse)
def current_run(service: UserStoriesDep):
    return StoryRunResponse.from_run(service.current_run(), service.machine)


@router.post("/run/answer", status_code=202, response_model=StoryRunResponse)
def answer(body: AnswerRequest, service: UserStoriesDep):
    return StoryRunResponse.from_run(service.answer(body.reply()), service.machine)


@router.post("/run/retry", status_code=202, response_model=StoryRunResponse)
def retry(service: UserStoriesDep):
    """Repeat the step that was cut."""
    return StoryRunResponse.from_run(service.retry(), service.machine)


@router.post("/run/abandon", response_model=StoryRunResponse)
def abandon(service: UserStoriesDep):
    """Close the run without saving its stories, so the backlog can start another one."""
    return StoryRunResponse.from_run(service.abandon(), service.machine)
