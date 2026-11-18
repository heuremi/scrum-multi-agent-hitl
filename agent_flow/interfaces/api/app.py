from fastapi import FastAPI

from agent_flow.application.ports import SessionService
from agent_flow.interfaces.api.errors import register_error_handlers
from agent_flow.interfaces.api.routers import project, sessions, tasks


def create_app(*, session_service: SessionService) -> FastAPI:
    app = FastAPI(title="Scrum multi-agent")
    app.state.session_service = session_service
    register_error_handlers(app)
    for router in (sessions.router, project.router, tasks.router):
        app.include_router(router, prefix="/api")
    return app
