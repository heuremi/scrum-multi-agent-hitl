from typing import Annotated

from fastapi import Depends, Request

from agent_flow.application.use_cases.task_development import TaskDevelopment


def get_task_development(request: Request) -> TaskDevelopment:
    return request.app.state.task_development


TaskDevelopmentDep = Annotated[TaskDevelopment, Depends(get_task_development)]
