"""The answers follow what the Atlassian MCP returned to getJiraIssue with fields ["status"] on 2026-12-18."""

import pytest

from agent_flow.application.ports import StoryTrackerError
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient, JiraMcpTaskTracker

SITE = "https://example.atlassian.net"


def tracker(answer):
    calls = []

    def call_tool(name, arguments):
        calls.append((name, arguments))
        return answer

    return JiraMcpTaskTracker(JiraMcpClient(SITE, "token", call_tool)), calls


def issue(category):
    return {"id": "10001", "key": "SCRUM-1",
            "fields": {"status": {"name": "Finalizado", "statusCategory": {"name": category}}}}


def test_a_task_in_the_done_category_is_done():
    assert tracker(issue("Done"))[0].is_done("SCRUM-1") is True


@pytest.mark.parametrize("category", ["To Do", "In Progress"])
def test_a_task_in_another_category_is_not_done(category):
    assert tracker(issue(category))[0].is_done("SCRUM-1") is False


def test_a_status_without_category_cannot_be_known():
    with pytest.raises(StoryTrackerError, match="SCRUM-1"):
        tracker({"key": "SCRUM-1", "fields": {}})[0].is_done("SCRUM-1")


def test_the_call_asks_only_for_the_status():
    jira, calls = tracker(issue("Done"))

    jira.is_done("SCRUM-1")

    assert calls == [("getJiraIssue", {"cloudId": SITE, "issueIdOrKey": "SCRUM-1", "fields": ["status"]})]
