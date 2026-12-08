from fastapi import FastAPI

from agent_flow.application.ports import DocumentReader
from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.interfaces.api.errors import register_error_handlers
from agent_flow.interfaces.api.routers import (
    backlog,
    burndown,
    connections as connections_router,
    definition_of_done,
    planning,
    project,
    survey,
    tasks,
)


def create_app(
    *,
    task_development: TaskDevelopment,
    user_stories: UserStories,
    sprint_planning: SprintPlanning,
    sprint_burndown: SprintBurndown,
    surveys: Surveys,
    connections: Connections,
    document_reader: DocumentReader,
) -> FastAPI:
    app = FastAPI(title="Scrum multi-agent")
    app.state.document_reader = document_reader
    app.state.task_development = task_development
    app.state.user_stories = user_stories
    app.state.sprint_planning = sprint_planning
    app.state.sprint_burndown = sprint_burndown
    app.state.surveys = surveys
    app.state.connections = connections
    register_error_handlers(app)
    routers = (
        tasks.router,
        backlog.router,
        planning.router,
        burndown.router,
        project.router,
        definition_of_done.router,
        survey.router,
        connections_router.router,
    )
    for router in routers:
        app.include_router(router, prefix="/api")
    return app
