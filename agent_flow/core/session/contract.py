from dataclasses import dataclass
from typing import Protocol

from agent_flow.workflows.records import Record

WAITING = "waiting"
STOPPED = "stopped"  # closed while an agent was working; resume repeats that step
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

    def start(self, issue_key: str) -> SessionStatus:
        """Create a new session for a Jira issue. Its id is in the returned SessionStatus.thread_id.

        Raise InvalidIssueKeyError if issue_key is not a Jira issue key.
        """
        ...

    def status(self, thread_id: str) -> SessionStatus: ...

    def resume(self, thread_id: str, reply: str | None = None) -> SessionStatus:
        """Answer the question (WAITING) or repeat the stopped step (STOPPED); raise ValueError otherwise."""
        ...

    def records(self, thread_id: str) -> list[Record]:
        """Records of a finished session; raise ValueError otherwise."""
        ...
