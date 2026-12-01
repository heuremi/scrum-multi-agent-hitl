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
from tests.fakes import ANSWERED_AT, DEFAULT_PRODUCT_GOAL, QUESTION, TEACHERS, FakeProductOwner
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
    return Backlog("b1", "Write the stories", "A course platform", list(stories), product_goal="Students follow their courses.")


def generate(product_owner, replies, max_refinements=3):
    graph = build_generate_graph(product_owner, max_refinements, checkpointer=InMemorySaver())
    return run_with_replies(graph, initial_generate_state(backlog()), replies)


def test_generate_ends_with_every_story_reviewed():
    product_owner = FakeProductOwner(stories=[DRAFT, {**DRAFT, "i_want": "to log out"}])

    result, questions = generate(product_owner, ["aprobar", "aprobar", "rechazar"])

    assert "Story 1 of 2" in questions[1]
    assert [s["status"] for s in result["in_review"]] == [APPROVED, REJECTED]
    assert result["product_goal"] == DEFAULT_PRODUCT_GOAL


def test_generate_asks_its_questions_before_writing():
    product_owner = FakeProductOwner(asks={"analyze_context": [QUESTION]}, stories=[DRAFT])

    result, questions = generate(product_owner, [[TEACHERS], "aprobar", "aprobar"])

    assert questions[0] == {"questions": [QUESTION]}
    assert questions[1].startswith("The Product Owner proposes this product goal:")
    assert result["context"].endswith("## Questions answered by the human\nQ: Who books the rooms?\nA: Teachers")


def test_a_context_that_needs_no_questions_stays_the_same():
    result, _ = generate(FakeProductOwner(stories=[]), ["aprobar"])

    assert result["context"] == "A course platform"


def test_generate_without_stories_ends_after_the_product_goal():
    result, _ = generate(FakeProductOwner(stories=[]), ["aprobar"])
    assert result["in_review"] == []


def test_the_product_goal_is_proposed_again_with_the_feedback_until_it_is_approved():
    product_owner = FakeProductOwner(product_goals=["Everything.", "Teachers book rooms."], stories=[])

    result, questions = generate(product_owner, ["Shorter", "aprobar"])

    assert questions[0].startswith("The Product Owner proposes this product goal:\nEverything.")
    assert ("propose_product_goal", None, "") in product_owner.calls
    assert ("propose_product_goal", "Everything.", "Shorter") in product_owner.calls
    assert (result["product_goal"], result["product_goal_refinements"]) == ("Teachers book rooms.", 1)


def test_after_the_last_refinement_the_reply_is_the_product_goal():
    product_owner = FakeProductOwner(product_goals=[f"Goal {n}" for n in range(6)], stories=[])
    feedback = [f"Change {n}" for n in range(5)]

    result, questions = generate(product_owner, [*feedback, "Teachers book rooms on their own."])

    assert "This was the last proposal" in questions[5]
    assert "This was the last proposal" not in questions[4]
    assert [call[0] for call in product_owner.calls].count("propose_product_goal") == 6
    assert result["product_goal"] == "Teachers book rooms on their own."
    last_review = [r for r in result["records"] if r.get("stage") == "product_goal"][-1]
    assert (last_review["approved"], last_review["feedback"]) == (False, "Teachers book rooms on their own.")


def test_approving_the_product_goal_records_no_feedback():
    result, _ = generate(FakeProductOwner(stories=[]), ["aprobar"])

    review = [r for r in result["records"] if r.get("stage") == "product_goal"][-1]
    assert (review["stage"], review["approved"], review["feedback"]) == ("product_goal", True, "")


def test_the_stories_are_written_toward_the_approved_product_goal():
    product_owner = FakeProductOwner(product_goals=["Teachers book rooms."], stories=[DRAFT])

    generate(product_owner, ["aprobar", "aprobar"])

    assert product_owner.product_goal_seen == "Teachers book rooms."


def test_feedback_refines_the_story_before_it_is_reviewed_again():
    product_owner = FakeProductOwner(stories=[DRAFT], refined=[{**DRAFT, "i_want": "to log in with Google"}])

    result, questions = generate(product_owner, ["aprobar", "use Google", "aprobar"])

    assert ("refine_story", "US-1", "use Google") in product_owner.calls
    assert "to log in with Google" in questions[2]
    assert result["in_review"][0]["refinements"] == 1
    assert result["in_review"][0]["status"] == APPROVED


def test_too_many_refinements_need_human_validation():
    product_owner = FakeProductOwner(stories=[DRAFT], refined=[DRAFT])

    result, _ = generate(product_owner, ["aprobar", "shorter", "even shorter"], max_refinements=1)

    assert result["in_review"][0]["status"] == NEEDS_HUMAN_VALIDATION


def test_the_questions_left_for_the_client_are_shown_in_the_review():
    draft = {**DRAFT, "open_questions": ["What is the budget?"]}

    result, questions = generate(FakeProductOwner(stories=[draft]), ["aprobar", "aprobar"])

    assert "Pending, to resolve with the client:\n1. What is the budget?" in questions[1]
    assert result["in_review"][0]["open_questions"] == ["What is the budget?"]


def test_add_writes_one_story_and_reviews_it():
    product_owner = FakeProductOwner(added=[{**DRAFT, "i_want": "to reset my password"}])
    graph = build_add_graph(product_owner, 3, checkpointer=InMemorySaver())
    state = initial_add_state(backlog(story(1, status=APPROVED), story(2, status=REJECTED)), "password reset")

    result, questions = run_with_replies(graph, state, ["aprobar"])

    assert ("add_story", "password reset") in product_owner.calls
    assert product_owner.product_goal_seen == "Students follow their courses."
    assert "Story 1 of 1" in questions[0]
    assert [(s["id"], s["status"]) for s in result["in_review"]] == [("US-3", APPROVED)]


def test_refine_applies_the_feedback_and_reviews_the_story():
    product_owner = FakeProductOwner(refined=[{**DRAFT, "i_want": "to log in with SSO"}])
    graph = build_refine_graph(product_owner, 3, checkpointer=InMemorySaver())
    old = story(1, status=APPROVED, tracker_key="MOCK-7")
    state = initial_refine_state(backlog(old), reopen(old, "Add SSO"))

    result, questions = run_with_replies(graph, state, ["aprobar"])

    assert ("refine_story", "US-1", "Add SSO") in product_owner.calls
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
    if record["kind"] == "agent_proposal":
        return record["kind"], record["step"]
    if record["kind"] == "human_review" and record["stage"] == "product_goal":
        return record["kind"], record["stage"], record["approved"]
    if record["kind"] == "human_review":
        return record["kind"], record["story"], record["status"]
    return record["kind"], record["story"]


def steps(records):
    return [step(record) for record in records]


def test_each_record_is_kept_once():
    """The generate flow nests two subgraphs: none of them gives back the records of the graph above."""
    refined = {**DRAFT, "i_want": "to log in with Google"}
    product_owner = FakeProductOwner(asks={"analyze_context": [QUESTION]}, stories=[DRAFT], refined=[refined])
    graph = build_user_stories_graph(product_owner, 3, checkpointer=InMemorySaver())

    replies = [[TEACHERS], "Shorter", "aprobar", "use Google", "aprobar"]
    result, _ = run_with_replies(graph, initial_generate_state(backlog()), replies)

    assert steps(result["records"]) == [
        ("agent_run", "analyze_context"),
        ("human_answer", None),
        ("agent_run", "propose_product_goal"),
        ("agent_proposal", "product_goal"),
        ("human_review", "product_goal", False),
        ("agent_run", "propose_product_goal"),
        ("agent_proposal", "product_goal"),
        ("human_review", "product_goal", True),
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

    result, _ = generate(product_owner, ["aprobar", "rechazar", "shorter", "even shorter"], max_refinements=1)

    reviews = [r for r in result["records"] if r["kind"] == "human_review" and r["stage"] == "story"]
    assert [(r["story"], r["status"], r["approved"], r["feedback"]) for r in reviews] == [
        ("US-1", REJECTED, False, ""),
        ("US-2", None, False, "shorter"),
        ("US-2", NEEDS_HUMAN_VALIDATION, False, "even shorter"),
    ]


def test_each_answer_to_the_product_owner_is_recorded_with_its_story():
    asks = {"analyze_context": [QUESTION, QUESTION], "generate_stories": [QUESTION], "refine_story": [QUESTION]}
    product_owner = FakeProductOwner(asks=asks, stories=[DRAFT], refined=[DRAFT])
    unknown = {"selected": [], "other": "", "unknown": True}
    other = {"selected": [], "other": "Only the staff", "unknown": False}

    replies = [[TEACHERS, unknown], "aprobar", [other], "use Google", [TEACHERS], "aprobar"]
    result, _ = generate(product_owner, replies)

    answers = [r for r in result["records"] if r["kind"] == "human_answer"]
    assert answers[0]["at"] == ANSWERED_AT
    assert [(r["story"], r["answer"], r["unknown"]) for r in answers] == [
        (None, "Teachers", False),
        (None, "No sé", True),
        (None, "Only the staff", False),
        ("US-1", "Teachers", False),
    ]


def test_every_answer_goes_to_one_section_of_the_context():
    asks = {"analyze_context": [QUESTION], "generate_stories": [QUESTION]}
    other = {"selected": [], "other": "Only the staff", "unknown": False}

    result, _ = generate(FakeProductOwner(asks=asks, stories=[DRAFT]), [[TEACHERS], "aprobar", [other], "aprobar"])

    assert result["context"].count("## Questions answered by the human") == 1
    assert result["context"].endswith("A: Teachers\n\nQ: Who books the rooms?\nA: Only the staff")
