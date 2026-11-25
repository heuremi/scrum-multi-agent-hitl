from typing import NotRequired, TypedDict

from agent_flow.domain.agent_run import Usage

# Values of Record["kind"].
AGENT_RUN = "agent_run"
HUMAN_REVIEW = "human_review"
AGENT_PROPOSAL = "agent_proposal"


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


class AgentProposal(Record):
    """What an agent proposed in one round of a step, and the problems the rules found in it."""

    agent: str
    step: str
    round: int
    story: str | None
    proposal: dict
    problems: list[str]


def review_record(stage: str, at: str, approved: bool, feedback: str) -> HumanReview:
    return {"kind": HUMAN_REVIEW, "at": at, "stage": stage, "approved": approved, "feedback": feedback}


def proposal_record(
    agent: str, step: str, round: int, story: str | None, proposal: dict, problems: list[str], at: str
) -> AgentProposal:
    return {
        "kind": AGENT_PROPOSAL,
        "at": at,
        "agent": agent,
        "step": step,
        "round": round,
        "story": story,
        "proposal": proposal,
        "problems": problems,
    }
