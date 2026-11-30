import pytest
from pydantic import ValidationError

from agent_flow.infrastructure.agents.product_owner.langchain.schemas import DraftAnswer, ProductGoalAnswer

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "Teachers book rooms.",
    "open_questions": [],
}


def test_a_complete_draft_is_valid():
    assert DraftAnswer(**DRAFT).model_dump() == DRAFT


def test_text_fields_are_trimmed():
    assert DraftAnswer(**{**DRAFT, "as_a": "  student  "}).as_a == "student"


@pytest.mark.parametrize("field", ["as_a", "i_want", "so_that", "source"])
def test_blank_text_fields_are_rejected(field):
    with pytest.raises(ValidationError, match="must not be empty"):
        DraftAnswer(**{**DRAFT, field: "   "})


def test_blank_criteria_are_dropped():
    draft = DraftAnswer(**{**DRAFT, "acceptance_criteria": ["Login works", "  "]})

    assert draft.acceptance_criteria == ["Login works"]


def test_a_story_needs_at_least_one_criterion():
    with pytest.raises(ValidationError, match="at least one acceptance criterion"):
        DraftAnswer(**{**DRAFT, "acceptance_criteria": ["", " "]})


def test_a_blank_product_goal_is_rejected():
    with pytest.raises(ValidationError, match="must not be empty"):
        ProductGoalAnswer(goal="   ")

    assert ProductGoalAnswer(goal="  Teachers book rooms.  ").goal == "Teachers book rooms."
