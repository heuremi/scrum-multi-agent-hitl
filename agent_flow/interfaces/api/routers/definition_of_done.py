from fastapi import APIRouter

from agent_flow.domain.definition_of_done import load_definition_of_done
from agent_flow.interfaces.api.schemas.definition_of_done import DefinitionOfDoneResponse

router = APIRouter(prefix="/definition-of-done", tags=["definition of done"])


@router.get("", response_model=DefinitionOfDoneResponse)
def get_definition_of_done():
    """What the whole team, agents and humans, must meet for a task to be done."""
    return DefinitionOfDoneResponse(markdown=load_definition_of_done())
