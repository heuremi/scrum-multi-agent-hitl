from typing import Any

from fastapi import APIRouter

from agent_flow.interfaces.api.dependencies import SessionServiceDep
from agent_flow.interfaces.api.schemas.sessions import (
    ReplyRequest,
    SessionCreated,
    SessionResponse,
    SessionSummary,
    StartSessionRequest,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionSummary])
def list_sessions(sessions: SessionServiceDep):
    raise NotImplementedError


@router.post("", status_code=202, response_model=SessionCreated)
def start_session(body: StartSessionRequest, sessions: SessionServiceDep):
    raise NotImplementedError


@router.get("/{thread_id}", response_model=SessionResponse)
def get_session(thread_id: str, sessions: SessionServiceDep):
    raise NotImplementedError


@router.get("/{thread_id}/events")
def session_events(thread_id: str, sessions: SessionServiceDep):
    """Server-sent events: first the stored events of the current step, then the new ones."""
    raise NotImplementedError


@router.post("/{thread_id}/reply", status_code=202, response_model=SessionResponse)
def reply(thread_id: str, body: ReplyRequest, sessions: SessionServiceDep):
    raise NotImplementedError


@router.post("/{thread_id}/retry", status_code=202, response_model=SessionResponse)
def retry(thread_id: str, sessions: SessionServiceDep):
    raise NotImplementedError


@router.post("/{thread_id}/stop", response_model=SessionResponse)
def stop(thread_id: str, sessions: SessionServiceDep):
    raise NotImplementedError


@router.post("/{thread_id}/abandon", response_model=SessionResponse)
def abandon(thread_id: str, sessions: SessionServiceDep):
    raise NotImplementedError


@router.get("/{thread_id}/records", response_model=list[dict[str, Any]])
def records(thread_id: str, sessions: SessionServiceDep):
    raise NotImplementedError
