"""What the ask_human server and the runner share: the tool's name, its messages and how to read its call."""

from agent_flow.domain.question import Question
from agent_flow.infrastructure.agents.human_questions import HumanQuestion

ASK_HUMAN_TOOL = "human_ask_human"
QUESTIONS_LEFT_ENV = "AGENT_FLOW_QUESTIONS_LEFT"
QUESTIONS_SENT = "Your questions were sent to the human. End your turn now: the answers will come in your next message."
ONE_CALL = "Nothing was asked: you already asked. Put all your questions in a single call."


def too_many(left: int) -> str:
    return (
        f"Nothing was asked: only {left} questions are left for this step."
        " Ask only the most important ones, or go on with what you know."
    )


def sent_questions(event: dict) -> list[Question] | None:
    """The questions of an ask_human call the server accepted, or None for any other event."""
    if event.get("type") != "tool_use":
        return None
    part = event.get("part")
    if not isinstance(part, dict) or part.get("tool") != ASK_HUMAN_TOOL:
        return None
    state = part.get("state")
    if not isinstance(state, dict) or state.get("status") != "completed" or state.get("output") != QUESTIONS_SENT:
        return None
    try:
        return [HumanQuestion.model_validate(raw).model_dump() for raw in state["input"]["questions"]]
    except (KeyError, TypeError, ValueError):
        return None
