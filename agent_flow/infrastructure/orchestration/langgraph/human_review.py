from langgraph.types import interrupt

from agent_flow.application.ports import ChatModel
from agent_flow.application.use_cases.approval import is_approved
from agent_flow.domain.records import review_record
from agent_flow.infrastructure.orchestration.langgraph.records import now


def make_human_review(build_question, approved_key, feedback_key, classifier: ChatModel, stage: str | None = None):
    """Build a node that pauses the graph, shows build_question(state) to the human and stores the verdict."""

    def human_review(state):
        reply = interrupt(build_question(state))
        answered_at = now()
        approved = is_approved(reply, classifier)
        update = {approved_key: True} if approved else {approved_key: False, feedback_key: reply}
        if stage is not None:
            update["records"] = [review_record(stage, answered_at, approved, "" if approved else reply)]
        return update

    return human_review
