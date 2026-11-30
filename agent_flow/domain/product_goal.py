"""The Product Goal: the future state of the product that the team works toward (Scrum Guide 2020)."""

from enum import StrEnum

from agent_flow.domain.story import APPROVE_WORDS

PRODUCT_GOAL = "product_goal"
MAX_PRODUCT_GOAL_REFINEMENTS = 5


class GoalReview(StrEnum):
    APPROVED = "approved"
    REFINE = "refine"
    WRITTEN_BY_HUMAN = "written_by_human"


def product_goal_review(reply: str, refinements: int) -> GoalReview:
    """What the human's reply to the proposed Product Goal means.

    "aprobar" keeps the proposal. Any other reply is feedback for the Product Owner to propose again,
    until it has refined the goal MAX_PRODUCT_GOAL_REFINEMENTS times: then the reply is the goal itself,
    and an empty reply keeps the last proposal.
    """
    text = reply.strip()
    if text.lower() in APPROVE_WORDS:
        return GoalReview.APPROVED
    if refinements < MAX_PRODUCT_GOAL_REFINEMENTS:
        return GoalReview.REFINE
    return GoalReview.WRITTEN_BY_HUMAN if text else GoalReview.APPROVED
