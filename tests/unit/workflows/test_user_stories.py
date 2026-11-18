from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.outcomes import COMPLETED
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import (
    build_user_stories_graph,
    initial_user_stories_state,
)
from tests.fakes import FakeProductOwner, FakeStoryTracker
from tests.helpers import run_with_replies

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def run(product_owner, tracker, replies):
    graph = build_user_stories_graph(product_owner, tracker, max_refinements=3, checkpointer=InMemorySaver())
    return run_with_replies(graph, initial_user_stories_state("Write the stories", "A course platform"), replies)


def test_approved_story_is_saved():
    tracker = FakeStoryTracker()

    result, _ = run(FakeProductOwner(stories=[DRAFT]), tracker, ["aprobar", "no"])

    assert result["outcome"] == COMPLETED
    assert result["summary"] == "US-1: saved as FAKE-1"
    assert tracker.stories[0][0] == "to log in"


def test_questions_are_asked_before_generating():
    product_owner = FakeProductOwner(questions=["Who are the users?"], stories=[DRAFT])

    result, questions = run(product_owner, FakeStoryTracker(), ["1. Students", "aprobar", "no"])

    assert "1. Who are the users?" in questions[0]
    assert "Students" in result["context"]


def test_feedback_refines_the_story_before_it_is_reviewed_again():
    product_owner = FakeProductOwner(stories=[DRAFT], refined=[{**DRAFT, "i_want": "to log in with Google"}])
    tracker = FakeStoryTracker()

    result, questions = run(product_owner, tracker, ["use Google", "aprobar", "no"])

    assert ("refine_story", "US-1", [], "use Google") in product_owner.calls
    assert "to log in with Google" in questions[1]
    assert result["stories"][0]["refinements"] == 1
    assert tracker.stories[0][0] == "to log in with Google"


def test_reworded_client_questions_are_not_asked_again():
    draft = {**DRAFT, "open_questions": ["What is the budget?"]}
    refined = {**DRAFT, "open_questions": ["What's the budget?"]}
    product_owner = FakeProductOwner(stories=[draft], refined=[refined])

    result, _ = run(product_owner, FakeStoryTracker(), ["no sé", "use Google", "aprobar", "no"])

    assert result["stories"][0]["client_questions"] == ["What is the budget?"]
    assert result["stories"][0]["open_questions"] == []


def test_missing_story_is_added_and_reviewed():
    product_owner = FakeProductOwner(stories=[DRAFT], added=[{**DRAFT, "i_want": "to reset my password"}])
    tracker = FakeStoryTracker()

    result, _ = run(product_owner, tracker, ["aprobar", "password reset", "aprobar", "no"])

    assert ("add_story", "password reset") in product_owner.calls
    assert [summary for summary, _ in tracker.stories] == ["to log in", "to reset my password"]


def test_rejected_story_is_not_saved():
    tracker = FakeStoryTracker()

    result, _ = run(FakeProductOwner(stories=[DRAFT]), tracker, ["rechazar", "no"])

    assert tracker.stories == []
    assert result["summary"] == "US-1: rejected (not saved)"
