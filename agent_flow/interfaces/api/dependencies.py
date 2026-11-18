from typing import Annotated

from fastapi import Depends, Request

from agent_flow.application.ports import SessionService


def get_session_service(request: Request) -> SessionService:
    return request.app.state.session_service


SessionServiceDep = Annotated[SessionService, Depends(get_session_service)]
