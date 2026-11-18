from fastapi import APIRouter

from agent_flow.interfaces.api.schemas.tasks import TaskResponse

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskResponse])
def list_tasks():
    """Jira tasks of the current ceremony, for example those of the open sprint."""
    raise NotImplementedError
