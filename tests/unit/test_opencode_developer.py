import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.definition_of_done import DEFINITION_OF_DONE_FILE
from agent_flow.domain.development import EventKind
from agent_flow.domain.pull_request import PullRequestVerdict
from agent_flow.domain.sprint_plan import MAX_TASK_HOURS
from agent_flow.infrastructure.agents.developer.opencode import prompts
from agent_flow.infrastructure.agents.developer.opencode.developer import (
    CONFIG,
    OpenCodeDeveloper,
    jira_mcp_env,
    pull_request_from,
    verdict_from,
    zai_env,
)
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


def test_zai_env_passes_the_key_where_opencode_reads_it():
    assert zai_env("key") == {"ZHIPU_API_KEY": "key"}


def test_zai_env_is_empty_without_a_key():
    assert zai_env(None) == {}
    assert zai_env("") == {}


def test_the_developer_gives_opencode_the_zai_key(tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model", zai_api_key="key")

    assert developer.runner.extra_env["ZHIPU_API_KEY"] == "key"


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
    developer.check_pull_request("SCRUM-1", PR)

    assert [event.title for event in events if event.kind == EventKind.RUN] == [
        "prepare_repo", "plan", "code", "commit", "check_pull_request"]


def git(path, *args):
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, *args], cwd=path, check=True, capture_output=True)


def repository(path):
    git(path, "init", "-q")
    (path / "a.txt").write_text("a", encoding="utf-8")
    return path


PR = "https://github.com/acme/app/pull/7"


def clone_of_a_remote(path, branch):
    source = path / "source"
    source.mkdir()
    git(source, "init", "-q", "-b", branch)
    git(source, "commit", "-q", "--allow-empty", "-m", "init")
    git(path, "clone", "-q", str(source), "clone")
    return path / "clone"


def test_a_delivery_that_ends_with_the_pull_request_line_succeeds(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    recording_runner(monkeypatch, developer, f"Committed abc123: feat: add a\nPull request: {PR}\n")

    result = developer.commit()

    assert result.success and result.pull_request == PR


def test_a_delivery_without_the_pull_request_line_fails_and_keeps_its_output(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    recording_runner(monkeypatch, developer, "The push failed: Authentication failed")

    result = developer.commit()

    assert not result.success and result.pull_request is None
    assert result.output == "The push failed: Authentication failed"


def test_a_pull_request_mentioned_before_the_end_of_the_reply_is_not_a_delivery(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    recording_runner(monkeypatch, developer, f"Pull request: {PR}\nBut the push of the last commit was rejected.")

    assert not developer.commit().success


@pytest.mark.parametrize("line", [
    f"Pull request: <{PR}>",
    f"Pull request: `{PR}`",
    f"**Pull request:** {PR}",
    f"- Pull request: {PR}",
    f"Pull request: [{PR}]({PR})",
    f"pull request: {PR}",
    f"Pull request: {PR}.",
])
def test_the_pull_request_line_may_carry_simple_formatting(line):
    assert pull_request_from(f"Pushed the branch.\n{line}\n") == PR


def test_the_pull_request_line_may_close_a_code_block():
    assert pull_request_from(f"Pushed the branch.\n```\nPull request: {PR}\n```") == PR


@pytest.mark.parametrize("line", [
    "Pull request: https://github.com/acme/app/pull/new/feat/SCRUM-1-add-a",
    "Pull request: https://example.com",
    f"Pull request: could not open it, see {PR}",
])
def test_only_the_address_of_an_opened_pull_request_counts(line):
    assert pull_request_from(f"Pushed the branch.\n{line}") is None


def test_a_delivery_that_opencode_did_not_finish_fails_even_with_the_line(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: AgentResult(False, f"Pull request: {PR}"))

    result = developer.commit()

    assert not result.success and result.pull_request is None


def test_a_delivery_of_an_already_committed_task_succeeds_without_a_new_commit(monkeypatch, tmp_path):
    repo = repository(tmp_path)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feat: add a")
    developer = OpenCodeDeveloper(repo, model="model")
    recording_runner(monkeypatch, developer, f"Nothing to commit; pushed the branch.\nPull request: {PR}")

    assert developer.commit().success


def test_a_delivery_on_the_default_branch_is_refused_without_running_the_agent(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(clone_of_a_remote(tmp_path, "trunk"), model="model")
    calls = recording_runner(monkeypatch, developer, f"Pull request: {PR}")

    result = developer.commit()

    assert not result.success and result.pull_request is None and calls == []
    assert "trunk" in result.output


def test_a_delivery_without_a_branch_is_refused_without_running_the_agent(monkeypatch, tmp_path):
    clone = clone_of_a_remote(tmp_path, "trunk")
    git(clone, "switch", "-q", "--detach")
    developer = OpenCodeDeveloper(clone, model="model")
    calls = recording_runner(monkeypatch, developer, f"Pull request: {PR}")

    assert not developer.commit().success and calls == []


def test_the_delivery_runs_the_deliver_agent_and_names_the_base_branch(monkeypatch, tmp_path):
    clone = clone_of_a_remote(tmp_path, "trunk")
    git(clone, "switch", "-q", "--create", "feat/SCRUM-1-add-a")
    developer = OpenCodeDeveloper(clone, model="model")
    calls = recording_runner(monkeypatch, developer, f"Pull request: {PR}")

    developer.commit("ses-1")

    (agent, message, _timeout, session), _options = calls[0]
    assert (agent, session) == ("deliver", "ses-1")
    assert message == prompts.commit_message("trunk") and "into `trunk`" in message


def test_without_a_known_default_branch_the_delivery_names_none(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(repository(tmp_path), model="model")
    calls = recording_runner(monkeypatch, developer, f"Pull request: {PR}")

    developer.commit()

    assert "into the repository's default branch" in calls[0][0][1]


def test_opencode_never_waits_for_a_git_password(tmp_path):
    env = OpenCodeDeveloper(tmp_path, model="model").runner.extra_env

    assert (env["GIT_TERMINAL_PROMPT"], env["GCM_INTERACTIVE"]) == ("0", "never")


def test_a_start_that_cannot_be_published_does_not_stop_the_step(monkeypatch, tmp_path):
    def broken(event):
        raise RuntimeError("The database is down")

    developer = OpenCodeDeveloper(tmp_path, model="model", on_event=broken)
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: AgentResult(True, "Done."))

    assert developer.plan("SCRUM-1").output == "Done."


def opencode_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def allowed(rules):
    return {(rule["action"], rule["resource"]) for rule in rules if rule["effect"] == "allow"}


def test_only_the_deliver_agent_can_commit_push_and_open_a_pull_request():
    agents = opencode_config()["agents"]
    assert {("shell", "git add *"), ("shell", "git commit *"), ("shell", "git push -u origin HEAD"),
            ("github_write_create_pull_request", "*")} <= allowed(agents["deliver"]["permissions"])
    for name, agent in agents.items():
        if name != "deliver":
            writes = {(action, resource) for action, resource in allowed(agent["permissions"])
                      if action.startswith("github_write") or resource.startswith(("git add", "git commit", "git push"))}
            assert not writes, name


def test_the_github_write_tools_are_denied_unless_an_agent_allows_them():
    config = opencode_config()
    assert {"action": "github_write_*", "resource": "*", "effect": "deny"} in config["permissions"]
    servers = config["mcp"]["servers"]
    assert servers["github_write"]["headers"]["X-MCP-Tools"] == "create_pull_request"
    assert "X-MCP-Readonly" not in servers["github_write"]["headers"]
    assert servers["github"]["headers"]["X-MCP-Readonly"] == "true"


def test_the_deliver_agent_cannot_edit_files_or_run_other_commands():
    rules = opencode_config()["agents"]["deliver"]["permissions"]
    assert {"action": "edit", "resource": "*", "effect": "deny"} in rules
    deny_all = rules.index({"action": "shell", "resource": "*", "effect": "deny"})
    assert deny_all < rules.index({"action": "shell", "resource": "git push -u origin HEAD", "effect": "allow"})


@pytest.mark.parametrize("line, verdict", [
    ("Pull request review: approved", PullRequestVerdict.APPROVED),
    ("**Pull request review:** merged without approval", PullRequestVerdict.MERGED_WITHOUT_APPROVAL),
    ("- Pull request review: `changes requested`", PullRequestVerdict.CHANGES_REQUESTED),
    ("Pull request review: closed.", PullRequestVerdict.CLOSED),
    ("pull request review: PENDING", PullRequestVerdict.PENDING),
])
def test_the_review_line_may_carry_simple_formatting(line, verdict):
    assert verdict_from(f"Read the reviews.\n{line}\n") == verdict


@pytest.mark.parametrize("reply", [
    "Approved and merged.",
    "Pull request review: looks good",
    "Pull request review: approved\nBut Jira did not let me move the issue.",
])
def test_a_reply_without_a_clear_last_verdict_is_pending(reply):
    assert verdict_from(reply) == PullRequestVerdict.PENDING


def test_the_check_runs_the_review_check_agent_in_the_same_session(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    calls = recording_runner(monkeypatch, developer, "Merged after Ana approved it.\nPull request review: approved")

    result = developer.check_pull_request("SCRUM-1", PR, session="s")

    (agent, message, timeout, session), _ = calls[0]
    assert (agent, timeout, session) == ("review_check", 300, "s")
    assert PR in message and "SCRUM-1" in message
    assert result.success and result.verdict == PullRequestVerdict.APPROVED


def test_the_check_keeps_the_tokens_of_its_run(monkeypatch, tmp_path):
    usage = {"input_tokens": 10, "output_tokens": 5, "reasoning_tokens": 0, "cache_read_tokens": 0}
    developer = OpenCodeDeveloper(tmp_path, model="model")
    monkeypatch.setattr(developer.runner, "run",
                        lambda *args, **options: AgentResult(True, "Pull request review: pending", usage=usage))

    assert developer.check_pull_request("SCRUM-1", PR).usage == usage


def test_a_check_that_opencode_did_not_finish_is_pending_even_with_the_line(monkeypatch, tmp_path):
    developer = OpenCodeDeveloper(tmp_path, model="model")
    monkeypatch.setattr(developer.runner, "run", lambda *args, **options: AgentResult(False, "Pull request review: approved"))

    result = developer.check_pull_request("SCRUM-1", PR)

    assert not result.success and result.verdict == PullRequestVerdict.PENDING


def test_a_reply_that_only_comments_does_not_replace_a_reviewers_decision():
    instructions = (CONFIG.parent / "system_prompts" / "github.md").read_text(encoding="utf-8")
    assert "reviews that only comment, or dismissed ones, do not replace it" in instructions


def test_only_the_review_check_agent_can_move_a_jira_issue():
    config = opencode_config()
    assert {"action": "jira_transitionJiraIssue", "resource": "*", "effect": "deny"} in config["permissions"]
    for name, agent in config["agents"].items():
        assert (("jira_transitionJiraIssue", "*") in allowed(agent["permissions"])) == (name == "review_check"), name


def test_the_review_check_agent_cannot_edit_files_run_commands_or_write_to_github():
    rules = opencode_config()["agents"]["review_check"]["permissions"]
    assert {"action": "edit", "resource": "*", "effect": "deny"} in rules
    assert {"action": "shell", "resource": "*", "effect": "deny"} in rules
    assert allowed(rules) == {("jira_transitionJiraIssue", "*")}
