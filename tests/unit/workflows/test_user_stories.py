from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import APPROVED, NEEDS_HUMAN_VALIDATION, REJECTED, new_story, reopen
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import (
    build_add_graph,
    build_generate_graph,
    build_refine_graph,
    build_user_stories_graph,
    initial_add_state,
    initial_generate_state,
    initial_refine_state,
)
from tests.fakes import FakeProductOwner
from tests.helpers import run_with_replies

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def story(number, **changes):
    return {**new_story(number, DRAFT), **changes}


def backlog(*stories):
    return Backlog("b1", "Write the stories", "A course platform", list(stories))


def generate(product_owner, replies, max_refinements=3):
    graph = build_generate_graph(product_owner, max_refinements, checkpointer=InMemorySaver())
    return run_with_replies(graph, initial_generate_state(backlog()), replies)


def test_generate_ends_with_every_story_reviewed():
    product_owner = FakeProductOwner(stories=[DRAFT, {**DRAFT, "i_want": "to log out"}])

    result, questions = generate(product_owner, ["aprobar", "rechazar"])

    assert "Story 1 of 2" in questions[0]
    assert [s["status"] for s in result["in_review"]] == [APPROVED, REJECTED]


def test_generate_asks_its_questions_before_writing():
    product_owner = FakeProductOwner(questions=["Who are the users?"], stories=[DRAFT])

    result, questions = generate(product_owner, ["1. Students", "aprobar"])

    assert "1. Who are the users?" in questions[0]
    assert "Students" in result["context"]


def test_generate_without_stories_ends_without_asking():
    result, _ = generate(FakeProductOwner(stories=[]), [])
    assert result["in_review"] == []


def test_feedback_refines_the_story_before_it_is_reviewed_again():
    product_owner = FakeProductOwner(stories=[DRAFT], refined=[{**DRAFT, "i_want": "to log in with Google"}])

    result, questions = generate(product_owner, ["use Google", "aprobar"])

    assert ("refine_story", "US-1", [], "use Google") in product_owner.calls
    assert "to log in with Google" in questions[1]
    assert result["in_review"][0]["refinements"] == 1
    assert result["in_review"][0]["status"] == APPROVED


def test_too_many_refinements_need_human_validation():
    product_owner = FakeProductOwner(stories=[DRAFT], refined=[DRAFT])

    result, _ = generate(product_owner, ["shorter", "even shorter"], max_refinements=1)

    assert result["in_review"][0]["status"] == NEEDS_HUMAN_VALIDATION


def test_reworded_client_questions_are_not_asked_again():
    draft = {**DRAFT, "open_questions": ["What is the budget?"]}
    refined = {**DRAFT, "open_questions": ["What's the budget?"]}
    product_owner = FakeProductOwner(stories=[draft], refined=[refined])

    result, _ = generate(product_owner, ["no sé", "use Google", "aprobar"])

    assert result["in_review"][0]["client_questions"] == ["What is the budget?"]
    assert result["in_review"][0]["open_questions"] == []


def test_add_writes_one_story_and_reviews_it():
    product_owner = FakeProductOwner(added=[{**DRAFT, "i_want": "to reset my password"}])
    graph = build_add_graph(product_owner, 3, checkpointer=InMemorySaver())
    state = initial_add_state(backlog(story(1, status=APPROVED), story(2, status=REJECTED)), "password reset")

    result, questions = run_with_replies(graph, state, ["aprobar"])

    assert ("add_story", "password reset") in product_owner.calls
    assert "Story 1 of 1" in questions[0]
    assert [(s["id"], s["status"]) for s in result["in_review"]] == [("US-3", APPROVED)]


def test_refine_applies_the_feedback_and_reviews_the_story():
    product_owner = FakeProductOwner(refined=[{**DRAFT, "i_want": "to log in with SSO"}])
    graph = build_refine_graph(product_owner, 3, checkpointer=InMemorySaver())
    old = story(1, status=APPROVED, tracker_key="MOCK-7")
    state = initial_refine_state(backlog(old), reopen(old, "Add SSO"))

    result, questions = run_with_replies(graph, state, ["aprobar"])

    assert ("refine_story", "US-1", [], "Add SSO") in product_owner.calls
    assert "to log in with SSO" in questions[0]
    assert result["in_review"][0]["status"] == APPROVED
    assert result["in_review"][0]["tracker_key"] == "MOCK-7"


def test_refine_does_not_show_the_old_version_as_an_approved_story():
    product_owner = FakeProductOwner(refined=[DRAFT])
    graph = build_refine_graph(product_owner, 3, checkpointer=InMemorySaver())
    old = story(1, status=APPROVED)
    state = initial_refine_state(backlog(old, story(2, status=APPROVED)), reopen(old, "Add SSO"))

    run_with_replies(graph, state, ["aprobar"])

    assert [s["id"] for s in product_owner.approved_seen] == ["US-2"]


def step(record):
    """The action of an agent run, the story and the status of a review, or the story of an answer."""
    if record["kind"] == "agent_run":
        return record["kind"], record["action"]
    if record["kind"] == "human_review":
        return record["kind"], record["story"], record["status"]
    return record["kind"], record["story"]


def steps(records):
    return [step(record) for record in records]


def test_each_record_is_kept_once():
    """The generate flow nests two subgraphs: none of them gives back the records of the graph above."""
    refined = {**DRAFT, "i_want": "to log in with Google"}
    product_owner = FakeProductOwner(questions=["Who are the users?"], stories=[DRAFT], refined=[refined])
    graph = build_user_stories_graph(product_owner, 3, checkpointer=InMemorySaver())

    result, _ = run_with_replies(graph, initial_generate_state(backlog()), ["1. Students", "use Google", "aprobar"])

    assert steps(result["records"]) == [
        ("agent_run", "analyze_context"),
        ("human_answer", None),
        ("agent_run", "generate_stories"),
        ("human_review", "US-1", None),
        ("agent_run", "refine_story"),
        ("human_review", "US-1", APPROVED),
        ("agent_run", "publish_stories"),
    ]
    run = result["records"][0]
    assert (run["agent"], run["model"]) == ("product_owner", "fake-model")


def test_the_add_flow_records_its_runs_and_its_review():
    product_owner = FakeProductOwner(added=[DRAFT])
    graph = build_user_stories_graph(product_owner, 3, checkpointer=InMemorySaver())

    result, _ = run_with_replies(graph, initial_add_state(backlog(), "log in"), ["aprobar"])

    assert steps(result["records"]) == [
        ("agent_run", "add_story"),
        ("human_review", "US-1", APPROVED),
        ("agent_run", "publish_stories"),
    ]


def test_asking_for_a_refine_is_recorded_as_the_review_that_sends_the_story_back():
    product_owner = FakeProductOwner(refined=[{**DRAFT, "i_want": "to log in with SSO"}])
    graph = build_user_stories_graph(product_owner, 3, checkpointer=InMemorySaver())
    old = story(1, status=APPROVED, tracker_key="MOCK-7")

    result, _ = run_with_replies(graph, initial_refine_state(backlog(old), reopen(old, "Add SSO")), ["aprobar"])

    assert steps(result["records"]) == [
        ("human_review", "US-1", None),
        ("agent_run", "refine_story"),
        ("human_review", "US-1", APPROVED),
        ("agent_run", "publish_stories"),
    ]
    assert result["records"][0]["feedback"] == "Add SSO"


def test_each_story_review_keeps_the_status_it_gave_and_the_feedback():
    product_owner = FakeProductOwner(stories=[DRAFT, {**DRAFT, "i_want": "to log out"}], refined=[DRAFT])

    result, _ = generate(product_owner, ["rechazar", "shorter", "even shorter"], max_refinements=1)

    reviews = [r for r in result["records"] if r["kind"] == "human_review"]
    assert [(r["story"], r["status"], r["approved"], r["feedback"]) for r in reviews] == [
        ("US-1", REJECTED, False, ""),
        ("US-2", None, False, "shorter"),
        ("US-2", NEEDS_HUMAN_VALIDATION, False, "even shorter"),
    ]
    assert {r["stage"] for r in reviews} == {"story"}


def test_each_answer_to_the_product_owner_is_recorded():
    with_questions = {**DRAFT, "open_questions": ["Which login?", "What is the budget?"]}
    product_owner = FakeProductOwner(questions=["Who are the users?"], stories=[with_questions], refined=[DRAFT])

    result, _ = generate(product_owner, ["1. Students", "With Google", "no sé", "aprobar"])

    answers = [r for r in result["records"] if r["kind"] == "human_answer"]
    assert [(r["story"], r["questions"], r["answer"], r["unknown"]) for r in answers] == [
        (None, ["Who are the users?"], "1. Students", False),
        ("US-1", ["Which login?"], "With Google", False),
        ("US-1", ["What is the budget?"], "no sé", True),
    ]
