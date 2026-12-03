from fastapi import FastAPI

from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.interfaces.api.errors import register_error_handlers
from agent_flow.interfaces.api.routers import backlog, definition_of_done, planning, project, survey, tasks


def create_app(
    *, task_development: TaskDevelopment, user_stories: UserStories, sprint_planning: SprintPlanning, surveys: Surveys
) -> FastAPI:
    app = FastAPI(title="Scrum multi-agent")
    app.state.task_development = task_development
    app.state.user_stories = user_stories
    app.state.sprint_planning = sprint_planning
    app.state.surveys = surveys
    register_error_handlers(app)
    for router in (tasks.router, backlog.router, planning.router, project.router, definition_of_done.router, survey.router):
        app.include_router(router, prefix="/api")
    return app
