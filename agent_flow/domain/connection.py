from dataclasses import dataclass
from enum import StrEnum


class ConnectionState(StrEnum):
    CONNECTED = "connected"
    NOT_CONFIGURED = "not_configured"
    FAILED = "failed"


@dataclass(frozen=True)
class ConnectionStatus:
    """What a check of one outside service found; the reason says why it is not connected."""

    id: str
    name: str
    state: ConnectionState
    reason: str = ""
