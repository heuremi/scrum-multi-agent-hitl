from fastapi import APIRouter

from agent_flow.interfaces.api.dependencies import ConnectionsDep
from agent_flow.interfaces.api.schemas.connections import ConnectionResponse

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("", response_model=list[ConnectionResponse])
def connections(service: ConnectionsDep):
    """Checks now the outside services the agents use: a service that fails is told in its state, not with an error."""
    return [ConnectionResponse.model_validate(status) for status in service.status()]
