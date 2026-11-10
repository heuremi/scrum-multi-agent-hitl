from langgraph.types import interrupt

from agent_flow.shared.approval import is_approved
from agent_flow.shared.ports import ChatModel


def make_human_review(build_question, approved_key, feedback_key, classifier: ChatModel | None = None):
    """Build a node that pauses the graph, shows a question to the human and stores the verdict.

    build_question(state) -> str is the text shown to the human.
    The node writes approved_key (bool) and, when not approved, the reply in feedback_key.
    """

    def human_review(state):
        reply = interrupt(build_question(state))
        if is_approved(reply, classifier):
            return {approved_key: True}
        return {approved_key: False, feedback_key: reply}

    return human_review
