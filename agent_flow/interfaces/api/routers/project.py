from fastapi import APIRouter

from agent_flow.interfaces.api.schemas.project import ProjectResponse

router = APIRouter(prefix="/project", tags=["project"])


@router.get("", response_model=ProjectResponse)
def get_project():
    raise NotImplementedError


@router.post("/advance", response_model=ProjectResponse)
def advance():
    """Move the project to the next ceremony when the rules allow it."""
    raise NotImplementedError
