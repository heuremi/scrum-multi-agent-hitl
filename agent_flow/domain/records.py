from typing import NotRequired, TypedDict

from agent_flow.domain.agent_run import CodeChanges, Usage
from agent_flow.domain.question import AskedQuestion
from agent_flow.domain.story import APPROVED, REJECTED

# Values of Record["kind"].
AGENT_RUN = "agent_run"
HUMAN_REVIEW = "human_review"
AGENT_PROPOSAL = "agent_proposal"
HUMAN_ANSWER = "human_answer"


class Record(TypedDict):
    kind: str
    at: str  # ISO 8601, UTC
    workflow: NotRequired[str]
    run: NotRequired[str]  # set when the records of several story runs are given together


class AgentRun(Record):
    agent: str
    action: str
    model: str | None
    duration_s: float
    success: bool
    usage: Usage | None
    questions: NotRequired[list[str]]
    changes: NotRequired[CodeChanges | None]


class HumanReview(Record):
    stage: str
    approved: bool
    feedback: str


class StoryReview(HumanReview):
    """The human's review of one user story (stage "story").

    status is the one the story got, or None when the human sent it back to refine with feedback.
    """

    story: str
    status: str | None


class HumanAnswer(Record):
    """The human's answer to one question of the Product Owner (records from older runs may hold several).

    story is the story the Product Owner was refining or adding, or None when it asked about the context
    or while generating the stories. unknown is True when the human answered "No sé", so the question is
    left for the client.
    """

    story: str | None
    questions: list[str]
    answer: str
    unknown: bool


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


def story_review_record(story: str, status: str | None, reply: str, at: str) -> StoryReview:
    """The reply is kept as feedback unless it only approved or rejected the story."""
    return {
        "kind": HUMAN_REVIEW,
        "at": at,
        "stage": "story",
        "approved": status == APPROVED,
        "feedback": "" if status in (APPROVED, REJECTED) else reply,
        "story": story,
        "status": status,
    }


def answer_record(story: str | None, asked: AskedQuestion) -> HumanAnswer:
    return {
        "kind": HUMAN_ANSWER,
        "at": asked["at"],
        "story": story,
        "questions": [asked["question"]],
        "answer": asked["answer"],
        "unknown": asked["unknown"],
    }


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
