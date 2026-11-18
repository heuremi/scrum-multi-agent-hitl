from pydantic import BaseModel

from agent_flow.application.ports import SessionStatus
from agent_flow.domain.ceremony import Ceremony


class StartSessionRequest(BaseModel):
    ceremony: Ceremony
    subject: str  # Jira issue key or sprint id


class SessionCreated(BaseModel):
    thread_id: str


class SessionSummary(BaseModel):
    thread_id: str
    ceremony: Ceremony
    subject: str
    state: str


class SessionResponse(BaseModel):
    thread_id: str
    state: str
    question: str | None = None
    outcome: str | None = None
    summary: str | None = None

    @classmethod
    def from_status(cls, status: SessionStatus) -> "SessionResponse":
        return cls(
            thread_id=status.thread_id,
            state=status.state,
            question=status.question,
            outcome=status.outcome,
            summary=status.summary,
        )


class ReplyRequest(BaseModel):
    reply: str
