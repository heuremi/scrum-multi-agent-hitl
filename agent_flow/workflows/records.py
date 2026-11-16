import operator
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated, NotRequired, TypedDict

from agent_flow.shared.ports import AgentResult, Usage

# Values of Record["kind"].
AGENT_RUN = "agent_run"
HUMAN_REVIEW = "human_review"


class Record(TypedDict):
    kind: str
    at: str  # ISO 8601, UTC
    workflow: NotRequired[str]  # set by core when the workflow ends


class AgentRun(Record):
    agent: str
    action: str
    model: str | None
    duration_s: float
    success: bool
    usage: Usage | None


class HumanReview(Record):
    stage: str
    approved: bool
    feedback: str


RecordLog = Annotated[list[Record], operator.add]


class Recorded(TypedDict):
    """Base for states that keep records."""

    records: RecordLog


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_agent(agent: str, action: str, call: Callable[[], AgentResult]) -> tuple[AgentResult, AgentRun]:
    at, start = now(), time.perf_counter()
    result = call()
    record: AgentRun = {
        "kind": AGENT_RUN,
        "at": at,
        "agent": agent,
        "action": action,
        "model": result.model,
        "duration_s": round(time.perf_counter() - start, 3),
        "success": result.success,
        "usage": result.usage,
    }
    return result, record


def review_record(stage: str, at: str, approved: bool, feedback: str) -> HumanReview:
    return {"kind": HUMAN_REVIEW, "at": at, "stage": stage, "approved": approved, "feedback": feedback}


def split_records(result: dict, workflow: str) -> tuple[dict, list[Record]]:
    """Take the records out of a finished workflow's state and tag them with the workflow."""
    rest = {key: value for key, value in result.items() if key != "records"}
    return rest, [{**record, "workflow": workflow} for record in result["records"]]
