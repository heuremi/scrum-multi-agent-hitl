import logging

from agent_flow.config import CLASSIFIER_MODEL
from agent_flow.shared.llm import get_chat_model
from agent_flow.shared.ports import ChatModel

logger = logging.getLogger(__name__)

INSTRUCTIONS = (
    "You are a classifier. A human reviewed a piece of work and wrote a reply. "
    "The reply may be in English or Spanish. "
    "If the reply approves the work without asking for any change (yes, si or similar), answer only: APPROVED. "
    "If it asks for changes, has doubts or is not clear, answer only: CHANGES. "
    "Do not write anything else."
)

EXACT_YES = ["yes", "si", "sí"]


def is_exact_yes(text):
    return text.strip().lower() in EXACT_YES


def is_approved(reply, classifier: ChatModel | None = None):
    if is_exact_yes(reply):
        return True

    try:
        if classifier is None:
            classifier = get_chat_model(CLASSIFIER_MODEL)
        answer = classifier.ask(INSTRUCTIONS, reply)
    except Exception as error:
        logger.warning("Could not reach the classifier, treating the reply as a change request: %s", error)
        return False

    text = answer.strip().strip(".*").upper()
    return text == "APPROVED"
