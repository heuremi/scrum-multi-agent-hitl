from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agent_flow.domain.backlog import BacklogExists, NoBacklog, NoRun, RunInProgress, StoryNotFound
from agent_flow.domain.development import MachineBusy, NotOwner, WrongStatus
from agent_flow.domain.story_run import NotRunOwner, StoriesAlreadySaved, WrongRunStatus
from agent_flow.domain.task import InvalidIssueKeyError, NoDevelopment, TaskAlreadyDone, TaskInProgress

STATUS_CODES = {
    InvalidIssueKeyError: 422,
    NoDevelopment: 404,
    NotOwner: 403,
    TaskAlreadyDone: 409,
    TaskInProgress: 409,
    MachineBusy: 409,
    WrongStatus: 409,
    NoBacklog: 404,
    StoryNotFound: 404,
    NoRun: 404,
    NotRunOwner: 403,
    BacklogExists: 409,
    RunInProgress: 409,
    WrongRunStatus: 409,
    StoriesAlreadySaved: 409,
}


def register_error_handlers(app: FastAPI):
    @app.exception_handler(NotImplementedError)
    async def not_implemented(request: Request, error: NotImplementedError):
        return JSONResponse(status_code=501, content={"detail": "Not implemented yet"})

    for error_type, status_code in STATUS_CODES.items():
        app.add_exception_handler(error_type, detail_handler(status_code))


def detail_handler(status_code: int):
    async def handler(request: Request, error: Exception):
        return JSONResponse(status_code=status_code, content={"detail": str(error)})

    return handler
