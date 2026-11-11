from dataclasses import dataclass
from typing import Protocol

WAITING = "waiting"
FINISHED = "finished"
NOT_FOUND = "not_found"


@dataclass
class SessionStatus:
    """What an interface needs to know about a session.

    question: text shown to the human (only when state is WAITING).
    outcome: machine-readable result code (only when state is FINISHED).
    summary: human-readable result (only when state is FINISHED).
    """

    thread_id: str
    state: str
    question: str | None = None
    outcome: str | None = None
    summary: str | None = None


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
