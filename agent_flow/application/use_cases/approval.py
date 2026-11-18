import logging

from agent_flow.application.ports import ChatModel
from agent_flow.domain.review import is_exact_yes

logger = logging.getLogger(__name__)

INSTRUCTIONS = (
    "You are a classifier. A human reviewed a piece of work and wrote a reply. "
    "The reply may be in English or Spanish. "
    "If the reply approves the work without asking for any change (yes, si or similar), answer only: APPROVED. "
    "If it asks for changes, has doubts or is not clear, answer only: CHANGES. "
    "Do not write anything else."
)


def is_approved(reply: str, classifier: ChatModel) -> bool:
    if is_exact_yes(reply):
        return True

    try:
        answer = classifier.ask(INSTRUCTIONS, reply)
    except Exception as error:
        logger.warning("Could not reach the classifier, treating the reply as a change request: %s", error)
        return False

    text = answer.strip().strip(".*").upper()
    return text == "APPROVED"
