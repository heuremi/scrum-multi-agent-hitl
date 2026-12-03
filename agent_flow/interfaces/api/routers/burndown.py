from fastapi import APIRouter

from agent_flow.interfaces.api.dependencies import SprintBurndownDep
from agent_flow.interfaces.api.schemas.burndown import SprintBurndownResponse

router = APIRouter(prefix="/sprint", tags=["sprint burndown"])


@router.get("/burndown", response_model=SprintBurndownResponse)
def burndown(service: SprintBurndownDep, sprint: int | None = None):
    """Hours left of the published tasks of a sprint (the current one by default), day by day, and the tasks completed."""
    return SprintBurndownResponse.model_validate(service.metrics(sprint))
