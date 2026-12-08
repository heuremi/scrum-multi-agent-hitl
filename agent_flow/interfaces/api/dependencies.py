from typing import Annotated

from fastapi import Depends, Request

from agent_flow.application.ports import DocumentReader
from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories


def get_task_development(request: Request) -> TaskDevelopment:
    return request.app.state.task_development


TaskDevelopmentDep = Annotated[TaskDevelopment, Depends(get_task_development)]


def get_user_stories(request: Request) -> UserStories:
    return request.app.state.user_stories


UserStoriesDep = Annotated[UserStories, Depends(get_user_stories)]


def get_document_reader(request: Request) -> DocumentReader:
    return request.app.state.document_reader


DocumentReaderDep = Annotated[DocumentReader, Depends(get_document_reader)]


def get_sprint_planning(request: Request) -> SprintPlanning:
    return request.app.state.sprint_planning


SprintPlanningDep = Annotated[SprintPlanning, Depends(get_sprint_planning)]


def get_sprint_burndown(request: Request) -> SprintBurndown:
    return request.app.state.sprint_burndown


SprintBurndownDep = Annotated[SprintBurndown, Depends(get_sprint_burndown)]


def get_surveys(request: Request) -> Surveys:
    return request.app.state.surveys


SurveysDep = Annotated[Surveys, Depends(get_surveys)]


def get_connections(request: Request) -> Connections:
    return request.app.state.connections


ConnectionsDep = Annotated[Connections, Depends(get_connections)]
