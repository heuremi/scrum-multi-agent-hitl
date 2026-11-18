from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agent_flow.domain.task import InvalidIssueKeyError


def register_error_handlers(app: FastAPI):
    @app.exception_handler(NotImplementedError)
    async def not_implemented(request: Request, error: NotImplementedError):
        return JSONResponse(status_code=501, content={"detail": "Not implemented yet"})

    @app.exception_handler(InvalidIssueKeyError)
    async def invalid_issue_key(request: Request, error: InvalidIssueKeyError):
        return JSONResponse(status_code=422, content={"detail": str(error)})
