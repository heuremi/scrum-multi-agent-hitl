from fastapi import FastAPI

from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.interfaces.api.errors import register_error_handlers
from agent_flow.interfaces.api.routers import backlog, project, tasks


def create_app(*, task_development: TaskDevelopment, user_stories: UserStories) -> FastAPI:
    app = FastAPI(title="Scrum multi-agent")
    app.state.task_development = task_development
    app.state.user_stories = user_stories
    register_error_handlers(app)
    for router in (tasks.router, backlog.router, project.router):
        app.include_router(router, prefix="/api")
    return app
