import json

from agent_flow.domain.story import new_story
from agent_flow.infrastructure.agents.product_owner.llm.product_owner import LlmProductOwner
from tests.fakes import FakeChatModel

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def test_reads_questions_even_inside_a_json_fence():
    model = FakeChatModel(['```json\n{"questions": ["Who are the users?"]}\n```'])

    assert LlmProductOwner(model).analyze_context("Write the stories", "A course platform") == ["Who are the users?"]


def test_generated_stories_are_drafts():
    model = FakeChatModel([json.dumps({"stories": [DRAFT]})])

    assert LlmProductOwner(model).generate_stories("Write the stories", "A course platform") == [DRAFT]


def test_refine_sends_the_story_and_the_new_feedback():
    model = FakeChatModel([json.dumps(DRAFT)])
    story = new_story(1, DRAFT)

    draft = LlmProductOwner(model).refine_story("Write", "Context", story, [], [], "use Google")

    _, user_prompt = model.questions[0]
    assert "[US-1]" in user_prompt
    assert "New feedback:\nuse Google" in user_prompt
    assert draft == DRAFT
