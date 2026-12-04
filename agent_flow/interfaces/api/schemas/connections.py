from typing import Literal

from pydantic import BaseModel, ConfigDict


class ConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    state: Literal["connected", "not_configured", "failed"]
    reason: str
