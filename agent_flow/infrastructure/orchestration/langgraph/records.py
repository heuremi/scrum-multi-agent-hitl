import operator
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated, TypedDict

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.records import AGENT_RUN, AgentRun, Record

RecordLog = Annotated[list[Record], operator.add]


class Recorded(TypedDict):
    """Base for states that keep records."""

    records: RecordLog


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_agent[T](agent: str, action: str, call: Callable[[], AgentResult[T]]) -> tuple[AgentResult[T], AgentRun]:
    """Run the agent and record it; an agent that paused to ask gives its own start and time, without the wait."""
    at, start = now(), time.perf_counter()
    result = call()
    record: AgentRun = {
        "kind": AGENT_RUN,
        "at": result.started_at or at,
        "agent": agent,
        "action": action,
        "model": result.model,
        "duration_s": result.duration_s if result.duration_s is not None else round(time.perf_counter() - start, 3),
        "success": result.success,
        "usage": result.usage,
        "questions": result.questions,
        "changes": result.changes,
    }
    return result, record


def split_records(result: dict, workflow: str) -> tuple[dict, list[Record]]:
    """Take the records out of a finished workflow's state and tag them with the workflow."""
    rest = {key: value for key, value in result.items() if key != "records"}
    return rest, [{**record, "workflow": workflow} for record in result.get("records", [])]
