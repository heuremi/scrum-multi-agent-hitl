import pytest

from agent_flow.domain.definition_of_done import load_definition_of_done
from agent_flow.domain.story import new_story
from agent_flow.infrastructure.agents.product_owner.langchain import prompts

DRAFT = {
    "as_a": "teacher",
    "i_want": "to book a room",
    "so_that": "I teach my class",
    "acceptance_criteria": ["The room is booked"],
    "source": "Teachers book rooms.",
    "open_questions": [],
}
WRITING = [prompts.generate_system(10), prompts.refine_system(10), prompts.add_story_system(10)]
SYSTEMS = [prompts.analyze_system(10), prompts.PROPOSE_PRODUCT_GOAL_SYSTEM, *WRITING]


@pytest.mark.parametrize("system", WRITING)
def test_the_tasks_that_write_stories_know_the_definition_of_done(system):
    assert load_definition_of_done().strip() in system
    assert "{{" not in system


@pytest.mark.parametrize(
    "system_prompt", [prompts.analyze_system, prompts.generate_system, prompts.refine_system, prompts.add_story_system]
)
def test_the_tasks_that_ask_know_the_limits_of_their_questions(system_prompt):
    system = system_prompt(7)

    assert "Each call takes 1 to 4 questions" in system
    assert "give 2 to 4 of them as options" in system
    assert "Ask at most 7 questions in total" in system
    assert "{{" not in system


@pytest.mark.parametrize("system", SYSTEMS)
def test_no_task_asks_for_json(system):
    """response_format gives the answer format, so a JSON instruction would contradict it."""
    assert "JSON" not in system


def test_the_refine_message_carries_the_story_and_what_the_human_said():
    story = {**new_story(1, DRAFT), "feedback_history": ["Add SSO", "Shorter"]}

    message = prompts.refine_message("Write the stories", "", story, "Shorter")

    assert "[US-1]" in message
    assert "New feedback:\nShorter" in message
    assert "Previous feedback (already applied):\n1. Add SSO" in message


def test_the_missing_story_request_is_in_the_message():
    message = prompts.add_story_message("Write the stories", "", "Cancel a booking")

    assert message.endswith("Missing story requested by the human:\nCancel a booking")
