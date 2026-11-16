from langgraph.types import interrupt

from agent_flow.shared.approval import is_approved
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.records import now, review_record


def make_human_review(
    build_question, approved_key, feedback_key, classifier: ChatModel | None = None, stage: str | None = None
):
    """Build a node that pauses the graph, shows a question to the human and stores the verdict.

    build_question(state) -> str is the text shown to the human.
    The node writes approved_key (bool) and, when not approved, the reply in feedback_key.
    """

    def human_review(state):
        reply = interrupt(build_question(state))
        answered_at = now()
        approved = is_approved(reply, classifier)
        update = {approved_key: True} if approved else {approved_key: False, feedback_key: reply}
        if stage is not None:
            update["records"] = [review_record(stage, answered_at, approved, "" if approved else reply)]
        return update

    return human_review
