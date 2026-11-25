import base64

from agent_flow.infrastructure.agents.developer.opencode import prompts
from agent_flow.infrastructure.agents.developer.opencode.developer import jira_mcp_env


def test_jira_mcp_env_encodes_the_credentials():
    env = jira_mcp_env("ana@example.com", "token")
    assert base64.b64decode(env["JIRA_MCP_AUTH"]).decode() == "ana@example.com:token"


def test_jira_mcp_env_is_empty_without_credentials():
    assert jira_mcp_env(None, "token") == {}
    assert jira_mcp_env("ana@example.com", "") == {}


STORY = {"key": "SCRUM-1", "summary": "Log in", "description": "As a user I want to log in.", "story_points": None}


def test_the_estimate_message_gives_the_goal_the_capacity_and_the_candidates():
    message = prompts.estimate_message("Users can log in.", [STORY], 20)

    assert "Sprint goal: Users can log in.\nCapacity: 20 story points." in message
    assert "[SCRUM-1] Log in\nStory points: not estimated\n\nAs a user I want to log in." in message
    assert message.endswith(prompts.selection_format(["SCRUM-1"]))


def test_the_selection_format_names_the_candidates_without_example_values():
    answer_format = prompts.selection_format(["SCRUM-1", "SCRUM-2"])

    expected = '{"story_points": {"SCRUM-1": <points>, "SCRUM-2": <points>}, "selected": [<keys of the selected stories>]}'
    assert expected in answer_format


def test_the_break_down_message_gives_the_story_with_its_points():
    message = prompts.break_down_message(STORY, 3.0, "")

    assert "[SCRUM-1] Log in\nStory points: 3" in message
    assert message.endswith(prompts.TASKS_FORMAT)


def test_feedback_messages_start_with_the_feedback_and_repeat_the_format():
    feedback = "The human reviewed your proposal and replied:\nSmaller tasks"

    assert prompts.break_down_message(STORY, 3.0, feedback).startswith(feedback)
    assert prompts.estimate_message("Goal.", [STORY], 20, feedback).endswith(prompts.selection_format(["SCRUM-1"]))
