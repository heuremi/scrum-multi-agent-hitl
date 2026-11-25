from typing import Annotated

from fastapi import Depends, Request

from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories


def get_task_development(request: Request) -> TaskDevelopment:
    return request.app.state.task_development


TaskDevelopmentDep = Annotated[TaskDevelopment, Depends(get_task_development)]


def get_user_stories(request: Request) -> UserStories:
    return request.app.state.user_stories


UserStoriesDep = Annotated[UserStories, Depends(get_user_stories)]
