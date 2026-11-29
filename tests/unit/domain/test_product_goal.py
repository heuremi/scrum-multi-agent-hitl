import pytest

from agent_flow.domain.product_goal import MAX_PRODUCT_GOAL_REFINEMENTS, GoalReview, product_goal_review


@pytest.mark.parametrize("reply", ["aprobar", " Aprobar ", "approve"])
def test_approving_keeps_the_proposal(reply):
    assert product_goal_review(reply, 0) == GoalReview.APPROVED
    assert product_goal_review(reply, MAX_PRODUCT_GOAL_REFINEMENTS) == GoalReview.APPROVED


def test_any_other_reply_is_feedback_while_the_product_owner_can_refine():
    assert product_goal_review("Make it shorter", 0) == GoalReview.REFINE
    assert product_goal_review("Make it shorter", MAX_PRODUCT_GOAL_REFINEMENTS - 1) == GoalReview.REFINE


def test_after_the_last_refinement_the_reply_is_the_goal_written_by_the_human():
    assert MAX_PRODUCT_GOAL_REFINEMENTS == 5
    assert product_goal_review("Teachers book rooms", MAX_PRODUCT_GOAL_REFINEMENTS) == GoalReview.WRITTEN_BY_HUMAN


def test_after_the_last_refinement_an_empty_reply_keeps_the_proposal():
    assert product_goal_review("  ", MAX_PRODUCT_GOAL_REFINEMENTS) == GoalReview.APPROVED
