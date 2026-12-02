import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import StoriesReviewed, WaitingForAnswer
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import APPROVED, REJECTED, new_story, reopen
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import build_user_stories_graph
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from tests.fakes import DEFAULT_PRODUCT_GOAL, QUESTION, TEACHERS, FakeProductOwner

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def workflow(product_owner):
    return LangGraphStoryWorkflow(build_user_stories_graph(product_owner, 3, checkpointer=InMemorySaver()))


def backlog(*stories):
    return Backlog("b1", "Write the stories", "A course platform", list(stories))


def test_generate_runs_until_every_story_is_reviewed():
    stories = workflow(FakeProductOwner(asks={"analyze_context": [QUESTION]}, stories=[DRAFT]))

    step = stories.generate("run-1", backlog())
    assert step == WaitingForAnswer("The Product Owner needs your answers to go on.", [QUESTION])

    step = stories.answer("run-1", [TEACHERS])
    assert step.question.startswith("The Product Owner proposes this product goal:")
    assert step.questions == []

    step = stories.answer("run-1", "aprobar")
    assert "Story 1 of 1" in step.question

    step = stories.answer("run-1", "aprobar")
    assert isinstance(step, StoriesReviewed)
    assert "Q: Who books the rooms?\nA: Teachers" in step.context
    assert step.product_goal == DEFAULT_PRODUCT_GOAL
    assert [s["status"] for s in step.new_stories] == [APPROVED]
    assert step.refined_stories == []
    assert step.published == {"US-1": "FAKE-1"}


def test_add_returns_the_new_story():
    stories = workflow(FakeProductOwner(added=[{**DRAFT, "i_want": "to log out"}]))

    stories.add("run-1", backlog(new_story(1, DRAFT)), "log out")
    step = stories.answer("run-1", "rechazar")

    assert [(s["id"], s["status"]) for s in step.new_stories] == [("US-2", REJECTED)]
    assert step.refined_stories == []


def test_refine_returns_the_refined_story():
    stories = workflow(FakeProductOwner(refined=[{**DRAFT, "i_want": "to log in with SSO"}]))
    old = {**new_story(1, DRAFT), "status": APPROVED}

    stories.refine("run-1", backlog(old), reopen(old, "Add SSO"))
    step = stories.answer("run-1", "aprobar")

    assert step.new_stories == []
    assert [s["i_want"] for s in step.refined_stories] == ["to log in with SSO"]


def test_runs_with_different_ids_do_not_mix():
    stories = workflow(FakeProductOwner(stories=[DRAFT], added=[{**DRAFT, "i_want": "to log out"}]))

    stories.generate("run-1", backlog())
    stories.add("run-2", backlog(new_story(1, DRAFT)), "log out")

    stories.answer("run-1", "aprobar")
    assert stories.answer("run-1", "aprobar").new_stories[0]["i_want"] == "to log in"
    assert stories.answer("run-2", "aprobar").new_stories[0]["i_want"] == "to log out"


def test_answer_fails_when_the_run_is_not_waiting():
    stories = workflow(FakeProductOwner(stories=[]))
    stories.generate("run-1", backlog())
    stories.answer("run-1", "aprobar")

    with pytest.raises(RuntimeError):
        stories.answer("run-1", "aprobar")


def test_the_three_flows_together_with_the_use_case():
    """Generate a backlog, add a story to it and refine the first one, as a student would."""
    product_owner = FakeProductOwner(
        stories=[DRAFT],
        added=[{**DRAFT, "i_want": "to log out"}],
        refined=[{**DRAFT, "i_want": "to log in with SSO"}],
    )
    backlogs = MemoryBacklogRepository()
    stories = UserStories(backlogs, workflow(product_owner), "this-machine", lambda job: job())

    stories.generate("Write the stories", "A course platform")
    stories.answer("aprobar")
    stories.answer("aprobar")
    assert backlogs.get().product_goal == DEFAULT_PRODUCT_GOAL

    stories.add("log out")
    stories.answer("aprobar")
    assert stories.current_run().summary == "US-2: saved as FAKE-2"
    assert product_owner.product_goal_seen == DEFAULT_PRODUCT_GOAL

    stories.refine("US-1", "Add SSO")
    stories.answer("aprobar")
    assert stories.current_run().summary == "US-1: updated FAKE-1"
    assert product_owner.product_goal_seen == DEFAULT_PRODUCT_GOAL
    assert backlogs.get().product_goal == DEFAULT_PRODUCT_GOAL

    saved = backlogs.get()
    assert [(s["id"], s["i_want"], s["tracker_key"]) for s in saved.stories] == [
        ("US-1", "to log in with SSO", "FAKE-1"),
        ("US-2", "to log out", "FAKE-2"),
    ]
    assert product_owner.calls[-1] == ("publish_stories", [("US-1", "FAKE-1", "to log in with SSO")])


def test_the_product_owner_publishes_the_approved_stories_and_the_ones_left_without_key():
    product_owner = FakeProductOwner(added=[{**DRAFT, "i_want": "to log out"}, {**DRAFT, "i_want": "to reset"}])
    stories = workflow(product_owner)
    left_out = {**new_story(1, DRAFT), "status": APPROVED}
    published = {**new_story(2, DRAFT), "status": APPROVED, "tracker_key": "SCRUM-2"}

    stories.add("run-1", backlog(left_out, published), "log out")
    step = stories.answer("run-1", "aprobar")

    assert product_owner.calls[-1] == ("publish_stories", [("US-3", "", "to log out"), ("US-1", "", "to log in")])
    assert step.published == {"US-3": "FAKE-1", "US-1": "FAKE-2"}


def test_nothing_is_published_when_no_story_is_approved():
    product_owner = FakeProductOwner(added=[{**DRAFT, "i_want": "to log out"}])
    stories = workflow(product_owner)

    stories.add("run-1", backlog(), "log out")
    step = stories.answer("run-1", "rechazar")

    assert step.published == {}
    assert "publish_stories" not in [call[0] for call in product_owner.calls]


def test_retry_publishes_again_after_the_product_owner_failed():
    product_owner = FakeProductOwner(added=[{**DRAFT, "i_want": "to log out"}], fail_publishing=True)
    stories = workflow(product_owner)
    stories.add("run-1", backlog(), "log out")

    with pytest.raises(RuntimeError, match="Jira is down"):
        stories.answer("run-1", "aprobar")

    product_owner.fail_publishing = False
    step = stories.retry("run-1")

    assert step.published == {"US-1": "FAKE-1"}
    assert [s["status"] for s in step.new_stories] == [APPROVED]


class ProductOwnerFailingOnTheSecondGoal(FakeProductOwner):
    """The model API fails the second time the Product Owner proposes the product goal."""

    def propose_product_goal(self, instruction, context, previous, feedback):
        if previous is not None and not getattr(self, "failed", False):
            self.failed = True
            raise RuntimeError("API down")
        return super().propose_product_goal(instruction, context, previous, feedback)


def test_retry_proposes_the_product_goal_again_after_the_product_owner_failed():
    product_owner = ProductOwnerFailingOnTheSecondGoal(product_goals=["Everything.", "Teachers book rooms."], stories=[])
    stories = workflow(product_owner)
    stories.generate("run-1", backlog())

    with pytest.raises(RuntimeError, match="API down"):
        stories.answer("run-1", "Shorter")

    step = stories.retry("run-1")
    assert step.question.startswith("The Product Owner proposes this product goal:\nTeachers book rooms.")

    step = stories.answer("run-1", "aprobar")
    assert step.product_goal == "Teachers book rooms."
    assert [r["round"] for r in stories.records("run-1") if r["kind"] == "agent_proposal"] == [1, 2]


class ProductOwnerFailingOnce(FakeProductOwner):
    """The model API fails the first time the Product Owner refines a story."""

    def __init__(self, **scripted):
        super().__init__(**scripted)
        self.failed = False

    def refine_story(self, *args):
        if not self.failed:
            self.failed = True
            raise RuntimeError("API down")
        return super().refine_story(*args)


def test_retry_continues_a_run_cut_by_an_error_without_losing_the_reviews():
    product_owner = ProductOwnerFailingOnce(
        stories=[DRAFT, {**DRAFT, "i_want": "to log out"}], refined=[{**DRAFT, "i_want": "to log out safely"}]
    )
    stories = workflow(product_owner)
    stories.generate("run-1", backlog())
    stories.answer("run-1", "aprobar")
    stories.answer("run-1", "aprobar")

    with pytest.raises(RuntimeError, match="API down"):
        stories.answer("run-1", "make it safer")

    step = stories.retry("run-1")
    assert "to log out safely" in step.question

    step = stories.answer("run-1", "aprobar")
    assert [(s["i_want"], s["status"]) for s in step.new_stories] == [
        ("to log in", APPROVED),
        ("to log out safely", APPROVED),
    ]


def test_retry_asks_the_question_of_a_step_that_failed_before_asking():
    product_owner = ProductOwnerFailingOnce(asks={"refine_story": [QUESTION]}, refined=[{**DRAFT, "i_want": "to log in with SSO"}])
    stories = workflow(product_owner)
    old = {**new_story(1, DRAFT), "status": APPROVED}

    with pytest.raises(RuntimeError, match="API down"):
        stories.refine("run-1", backlog(old), reopen(old, "Add SSO"))

    assert stories.retry("run-1") == WaitingForAnswer("The Product Owner needs your answers to go on.", [QUESTION])
    assert "to log in with SSO" in stories.answer("run-1", [TEACHERS]).question


def test_retry_of_a_waiting_run_shows_the_same_question():
    stories = workflow(FakeProductOwner(stories=[DRAFT]))
    first = stories.generate("run-1", backlog())

    assert stories.retry("run-1") == first


def test_retry_of_an_ended_run_returns_its_result_again():
    """The graph ended but the stories were not saved (the database failed): retry gives them back."""
    stories = workflow(FakeProductOwner(stories=[DRAFT]))
    stories.generate("run-1", backlog())
    stories.answer("run-1", "aprobar")
    ended = stories.answer("run-1", "aprobar")

    assert stories.retry("run-1") == ended


def test_the_records_of_a_run_come_from_its_state():
    stories = workflow(FakeProductOwner(stories=[DRAFT]))

    stories.generate("run-1", backlog())
    stories.answer("run-1", "aprobar")
    stories.answer("run-1", "aprobar")

    kinds = [record["kind"] for record in stories.records("run-1")]
    assert kinds == [
        "agent_run",
        "agent_run",
        "agent_proposal",
        "human_review",
        "agent_run",
        "human_review",
        "agent_run",
    ]


def test_a_run_without_records_gives_none():
    """Like a run saved before the records existed."""
    assert workflow(FakeProductOwner()).records("old-run") == []
