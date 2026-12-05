import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.definition_of_done import DEFINITION_OF_DONE_FILE
from agent_flow.domain.development import EventKind
from agent_flow.domain.sprint_plan import MAX_TASK_HOURS
from agent_flow.infrastructure.agents.developer.opencode import prompts
from agent_flow.infrastructure.agents.developer.opencode.developer import CONFIG, OpenCodeDeveloper, jira_mcp_env
from agent_flow.infrastructure.agents.developer.opencode.prompts import SCOPE_REMINDER, answers_message


def test_jira_mcp_env_passes_the_key():
    assert jira_mcp_env("key") == {"JIRA_MCP_AUTH": "key"}


def test_jira_mcp_env_is_empty_without_a_key():
    assert jira_mcp_env(None) == {}
    assert jira_mcp_env("") == {}


def test_opencode_sends_the_jira_key_as_bearer():
    server = json.loads(CONFIG.read_text(encoding="utf-8"))["mcp"]["servers"]["jira"]

    assert server["headers"]["Authorization"] == "Bearer {env:JIRA_MCP_AUTH}"


def test_the_developer_gives_opencode_the_jira_key(tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model", jira_api_token="key")

    assert developer.runner.extra_env["JIRA_MCP_AUTH"] == "key"


def test_opencode_gets_the_definition_of_done_as_an_instruction(tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    instructions = json.loads(CONFIG.read_text(encoding="utf-8"))["instructions"]

    assert "{env:AGENT_FLOW_DEFINITION_OF_DONE}" in instructions
    assert Path(developer.runner.extra_env["AGENT_FLOW_DEFINITION_OF_DONE"]) == DEFINITION_OF_DONE_FILE


def test_opencode_starts_the_ask_human_server_with_this_python_and_this_repo(tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    server = json.loads(CONFIG.read_text(encoding="utf-8"))["mcp"]["servers"]["human"]
    assert server["command"][0] == "{env:AGENT_FLOW_PYTHON}" and server["cwd"] == "{env:AGENT_FLOW_ROOT}"
    assert Path(developer.runner.extra_env["AGENT_FLOW_PYTHON"]) == Path(sys.executable)
    assert (Path(developer.runner.extra_env["AGENT_FLOW_ROOT"]) / "agent_flow").is_dir()


def test_with_answers_the_plan_goes_on_in_the_same_session(monkeypatch, tmp_path):
    calls = []
    developer = OpenCodeDeveloper(tmp_path, model="model")
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: calls.append((args, options)) or AgentResult(True, "Plan."))
    answers = [{"question": "Which language?", "answer": "No sé", "unknown": True, "at": "t"}]
    developer.plan("SCRUM-1", "ignored feedback", "ses-1", answers=answers, questions_left=2)
    (agent, message, _timeout, session), options = calls[0]
    assert (agent, session, options["questions_left"]) == ("plan", "ses-1", 2)
    assert "Q: Which language?\nA: No sé" in message and "ignored feedback" not in message


def test_the_answers_message_says_what_no_se_means_and_keeps_the_scope():
    message = answers_message("code", [{"question": "Q?", "answer": "No sé", "unknown": True, "at": "t"}])
    assert 'Where the answer is "No sé"' in message and SCOPE_REMINDER in message
    assert message.endswith("Then go on implementing, as your instructions say.")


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
    assert f"Each task takes at most {MAX_TASK_HOURS} hours" in message
    assert message.endswith(prompts.TASKS_FORMAT)


def test_feedback_messages_start_with_the_feedback_and_repeat_the_format():
    feedback = "The human reviewed your proposal and replied:\nSmaller tasks"

    assert prompts.break_down_message(STORY, 3.0, feedback).startswith(feedback)
    assert prompts.estimate_message("Goal.", [STORY], 20, feedback).endswith(prompts.selection_format(["SCRUM-1"]))


ANSWERS = [{"question": "Is the login by email?", "answer": "Yes", "unknown": False, "at": "t"}]


def recording_runner(monkeypatch, developer, output):
    calls = []
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: calls.append((args, options)) or AgentResult(True, output))
    return calls


def test_the_estimate_gets_the_questions_left(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    calls = recording_runner(monkeypatch, developer, "Selection.")
    developer.estimate("Users can log in.", [STORY], 20, questions_left=3)
    (agent, message, _timeout, _session), options = calls[0]
    assert (agent, options["questions_left"]) == ("planning", 3)
    assert message == prompts.estimate_message("Users can log in.", [STORY], 20)


def test_with_answers_the_estimate_goes_on_in_the_same_session_and_repeats_the_format(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    calls = recording_runner(monkeypatch, developer, "Selection.")
    developer.estimate("Users can log in.", [STORY], 20, "ignored feedback", "ses-1", answers=ANSWERS, questions_left=2)
    (agent, message, _timeout, session), options = calls[0]
    assert (agent, session, options["questions_left"]) == ("planning", "ses-1", 2)
    assert "Q: Is the login by email?\nA: Yes" in message and "ignored feedback" not in message
    assert 'Where the answer is "No sé"' in message and SCOPE_REMINDER not in message
    assert message.endswith(prompts.selection_format(["SCRUM-1"]))


def test_with_answers_the_break_down_goes_on_in_the_same_session_and_repeats_the_format(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    calls = recording_runner(monkeypatch, developer, "Tasks.")
    developer.break_down(STORY, 3.0, "", "ses-1", answers=ANSWERS, questions_left=1)
    (agent, message, _timeout, session), options = calls[0]
    assert (agent, session, options["questions_left"]) == ("planning", "ses-1", 1)
    assert f"Each task takes at most {MAX_TASK_HOURS} hours" in message
    assert message.endswith(prompts.TASKS_FORMAT)


PLAN = {
    "goal": "Users can log in.",
    "stories": [
        {
            "key": "SCRUM-1",
            "story_points": 3.0,
            "tasks": [{"summary": "Form", "description": "Build it.", "acceptance_criteria": ["Shows fields"], "hours": 1.5}],
        }
    ],
}


def test_the_publish_message_gives_the_site_the_sprint_and_the_approved_plan():
    message = prompts.publish_message(
        PLAN, "Sprint 1", date(2026, 11, 24), date(2026, 12, 8), "https://example.atlassian.net", "SCRUM"
    )

    assert "create only what is missing" in message  # a retry after a cut sends this same message
    assert "Jira site: https://example.atlassian.net\nProject: SCRUM\n" in message
    assert "Sprint: Sprint 1, from 2026-11-24 to 2026-12-08.\nSprint goal: Users can log in." in message
    assert "[SCRUM-1] Story points: 3\n\nTask 1: Form (1.5 hours)\nBuild it.\n\nAcceptance criteria:\n1. Shows fields" in message
    assert message.endswith(prompts.publication_format(["SCRUM-1"]))


def test_the_publication_format_names_the_stories_without_example_values():
    answer_format = prompts.publication_format(["SCRUM-1", "SCRUM-2"])

    expected = '{"sprint_id": <id of the sprint>, "stories": {"SCRUM-1": [<keys of its tasks>], "SCRUM-2": [<keys of its tasks>]}}'
    assert expected in answer_format


def test_publishing_again_asks_to_check_what_is_already_published():
    feedback = "Your last answer breaks these rules. Fix them:\n- no JSON"

    message = prompts.publish_message(PLAN, "Sprint 1", date(2026, 11, 24), date(2026, 12, 8), "site", "SCRUM", feedback)

    assert message.startswith(feedback)
    assert "so you create nothing twice" in message
    assert message.endswith(prompts.publication_format(["SCRUM-1"]))


def test_each_development_step_publishes_its_start(monkeypatch, tmp_path):
    events = []
    developer = OpenCodeDeveloper(tmp_path, model="model", on_event=events.append)
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: AgentResult(True, "Done."))

    developer.prepare_repo("SCRUM-1")
    developer.plan("SCRUM-1")
    developer.code("SCRUM-1")
    developer.commit()

    assert [event.title for event in events if event.kind == EventKind.RUN] == ["prepare_repo", "plan", "code", "commit"]


def git(path, *args):
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, *args], cwd=path, check=True, capture_output=True)


def repository(path):
    git(path, "init", "-q")
    (path / "a.txt").write_text("a", encoding="utf-8")
    return path


def test_a_commit_run_that_creates_no_commit_fails_and_keeps_its_output(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: AgentResult(True, "Author identity unknown"))

    result = developer.commit()

    assert not result.success and result.output == "Author identity unknown"


def test_a_commit_run_that_creates_a_commit_succeeds(monkeypatch, tmp_path):
    def commits(*args, **options):
        git(tmp_path, "add", "-A")
        git(tmp_path, "commit", "-q", "-m", "feat: add a")
        return AgentResult(True, "Committed.")

    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    monkeypatch.setattr(developer.runner, "run", commits)

    assert developer.commit().success


def test_a_start_that_cannot_be_published_does_not_stop_the_step(monkeypatch, tmp_path):
    def broken(event):
        raise RuntimeError("The database is down")

    developer = OpenCodeDeveloper(tmp_path, model="model", on_event=broken)
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: AgentResult(True, "Done."))

    assert developer.plan("SCRUM-1").output == "Done."
