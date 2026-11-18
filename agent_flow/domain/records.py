from typing import NotRequired, TypedDict

from agent_flow.domain.agent_run import Usage

# Values of Record["kind"].
AGENT_RUN = "agent_run"
HUMAN_REVIEW = "human_review"


class Record(TypedDict):
    kind: str
    at: str  # ISO 8601, UTC
    workflow: NotRequired[str]  # set by the ceremony when the workflow ends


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


def review_record(stage: str, at: str, approved: bool, feedback: str) -> HumanReview:
    return {"kind": HUMAN_REVIEW, "at": at, "stage": stage, "approved": approved, "feedback": feedback}
