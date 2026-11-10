from dataclasses import dataclass, field
from typing import Protocol

WAITING = "waiting" 
FINISHED = "finished"
NOT_FOUND = "not_found"


@dataclass
class SessionStatus:
    thread_id: str
    state: str
    question: str | None = None
    values: dict = field(default_factory=dict)


class SessionService(Protocol):
    """
    Contract used by every interface to drive a session.
    """

    def start(self, task: str) -> SessionStatus:
        """Create a new session. Its id is in the returned SessionStatus.thread_id."""
        ...

    def status(self, thread_id: str) -> SessionStatus: ...

    def resume(self, thread_id: str, reply: str) -> SessionStatus:
        """Raise ValueError if the session is not waiting for a reply."""
        ...
