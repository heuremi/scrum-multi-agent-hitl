import pytest

from agent_flow.domain.story import (
    ALL_REVIEWED,
    ANSWER_QUESTION,
    APPROVED,
    NEEDS_HUMAN_VALIDATION,
    PENDING,
    REFINE,
    REJECTED,
    REVIEW,
    approved_context,
    is_client_question,
    is_unknown_answer,
    new_story,
    reopen,
    next_story_step,
    review_decision,
    update_story,
)

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def story(**changes):
    return {**new_story(1, DRAFT), **changes}


@pytest.mark.parametrize("reply, status", [("aprobar", APPROVED), (" Approve ", APPROVED), ("rechazar", REJECTED)])
def test_review_decision_for_approve_and_reject_words(reply, status):
    assert review_decision(reply, refinements=0, max_refinements=3) == status


def test_feedback_keeps_refining_below_the_limit():
    assert review_decision("add Google login", refinements=2, max_refinements=3) is None


def test_feedback_at_the_limit_needs_human_validation():
    assert review_decision("add Google login", refinements=3, max_refinements=3) == NEEDS_HUMAN_VALIDATION


def test_all_reviewed_when_the_index_passes_the_last_story():
    assert next_story_step([story()], 1) == ALL_REVIEWED


def test_open_questions_are_answered_first():
    assert next_story_step([story(open_questions=["Which roles?"])], 0) == ANSWER_QUESTION


def test_new_answers_refine_the_story():
    assert next_story_step([story(answers=["Q: Which roles?\nA: Students"])], 0) == REFINE


def test_new_feedback_refines_the_story():
    assert next_story_step([story(feedback_history=["shorter"])], 0) == REFINE


def test_a_story_without_pending_changes_is_reviewed():
    assert next_story_step([story()], 0) == REVIEW


def test_update_story_returns_a_copy():
    stories = [story()]
    updated = update_story(stories, 0, {"status": APPROVED})
    assert updated[0]["status"] == APPROVED
    assert stories[0]["status"] != APPROVED


def test_reworded_client_question_is_recognized():
    assert is_client_question("What's the budget?", ["What is the budget?"])
    assert not is_client_question("Who are the users?", ["What is the budget?"])


def test_unknown_reply():
    assert is_unknown_answer(" No sé ")


def test_new_story_is_not_tracked_yet():
    assert new_story(1, DRAFT)["tracker_key"] == ""


def test_reopen_starts_a_new_refinement_round():
    reopened = reopen(story(status=APPROVED, refinements=3, feedback_history=["a", "b", "c"]), "Add SSO")

    assert reopened["status"] == PENDING
    assert reopened["feedback_history"] == ["Add SSO"]
    assert reopened["refinements"] == 0
    assert next_story_step([reopened], 0) == REFINE


def test_approved_context_counts_a_story_in_review_only_in_its_new_version():
    existing = [story(status=APPROVED), {**story(status=APPROVED), "id": "US-2"}]
    in_review = [story(status=APPROVED, i_want="to log in with SSO")]

    approved = approved_context(existing, in_review)

    assert [(s["id"], s["i_want"]) for s in approved] == [("US-2", "to log in"), ("US-1", "to log in with SSO")]


def test_approved_context_skips_stories_that_are_not_approved():
    assert approved_context([story(status=REJECTED)], [{**story(), "id": "US-2"}]) == []
