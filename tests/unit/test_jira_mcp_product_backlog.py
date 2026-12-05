"""The answers follow what the Atlassian MCP returned to a read-only search on 2026-11-25, with made-up data."""

import asyncio

import pytest

from agent_flow.application.ports import StoryTrackerError
from agent_flow.infrastructure.story_tracker.jira_mcp import (
    JiraMcpClient,
    JiraMcpProductBacklog,
    answer_data,
    backlog_item,
    backlog_jql,
    root_cause,
)

POINTS = "customfield_10016"


def issue(key, summary, description=None, points=None):
    story_points = {"id": POINTS} if points is None else {"id": POINTS, "value": points}
    fields = {"summary": summary, "customFields": {"Story point estimate": story_points}}
    if description is not None:
        fields["description"] = description
    return {"id": "10000", "key": key, "fields": fields}


def reader(pages):
    """A backlog whose MCP calls return the given pages in order and are kept in calls."""
    calls = []

    def call_tool(name, arguments):
        calls.append((name, arguments))
        return pages[len(calls) - 1]

    jira = JiraMcpClient("https://example.atlassian.net", "token", call_tool)
    return JiraMcpProductBacklog(jira, "SCRUM", POINTS), calls


def test_reads_the_stories_of_the_backlog_in_order():
    page = {
        "isLast": True,
        "appliedContentFormat": "markdown",
        "issues": [
            issue("SCRUM-7", "Log in", "As a user I want to log in.\n\n**Criteria**", points=3),
            issue("SCRUM-2", "Log out"),
        ],
    }
    backlog, calls = reader([page])

    assert backlog.items() == [
        {"key": "SCRUM-7", "summary": "Log in", "description": "As a user I want to log in.\n\n**Criteria**", "story_points": 3.0},
        {"key": "SCRUM-2", "summary": "Log out", "description": "", "story_points": None},
    ]
    name, arguments = calls[0]
    assert name == "searchJiraIssuesUsingJql"
    assert arguments["cloudId"] == "https://example.atlassian.net"
    assert arguments["jql"] == backlog_jql("SCRUM")
    assert arguments["fields"] == ["summary", "description", POINTS]
    assert arguments["view"] == "evidence"  # the compact view leaves the descriptions out
    assert "nextPageToken" not in arguments


def test_reads_every_page():
    pages = [
        {"isLast": False, "nextPageToken": "page-2", "issues": [issue("SCRUM-1", "One")]},
        {"isLast": True, "issues": [issue("SCRUM-2", "Two")]},
    ]
    backlog, calls = reader(pages)

    assert [item["key"] for item in backlog.items()] == ["SCRUM-1", "SCRUM-2"]
    assert calls[1][1]["nextPageToken"] == "page-2"


def test_the_backlog_is_the_open_stories_outside_open_and_future_sprints_in_rank_order():
    assert backlog_jql("SCRUM") == (
        'project = "SCRUM" AND issuetype = Story AND statusCategory != Done'
        " AND (sprint is EMPTY OR sprint not in (openSprints(), futureSprints())) ORDER BY Rank"
    )


def test_story_points_come_from_the_configured_field_only():
    other_field = {"summary": "Log in", "customFields": {"Other": {"id": "customfield_99", "value": 8}}}

    assert backlog_item({"key": "SCRUM-1", "fields": other_field}, POINTS)["story_points"] is None
    assert backlog_item(issue("SCRUM-1", "Log in", points=2.5), POINTS)["story_points"] == 2.5


def test_answer_data_returns_the_data_object():
    assert answer_data(False, ['{"data": {"isLast": true, "issues": []}}']) == {"isLast": True, "issues": []}


@pytest.mark.parametrize(
    ("is_error", "text", "message"),
    [
        (True, "Unauthorized", "Jira answered with an error: Unauthorized"),
        (False, "<html>login</html>", "Jira did not answer with JSON"),
        (False, '{"issues": []}', "Jira answered in an unknown shape"),
    ],
)
def test_a_bad_answer_is_a_story_tracker_error(is_error, text, message):
    with pytest.raises(StoryTrackerError, match=message):
        answer_data(is_error, [text])


def test_root_cause_opens_the_error_groups_of_the_mcp_client():
    error = ExceptionGroup("task group", [ExceptionGroup("inner", [ConnectionError("401 Unauthorized")])])

    assert str(root_cause(error)) == "401 Unauthorized"


def test_the_client_sends_the_service_account_key_as_bearer(monkeypatch):
    sent = {}

    def http_client(headers=None, **kwargs):
        sent.update(headers or {})
        raise ConnectionError("stop before the network")

    monkeypatch.setattr("agent_flow.infrastructure.story_tracker.jira_mcp.create_mcp_http_client", http_client)

    with pytest.raises(StoryTrackerError):
        JiraMcpClient("https://example.atlassian.net", "key").call("anyTool", {})

    assert sent == {"Authorization": "Bearer key"}


def test_an_error_without_words_is_told_by_its_type(monkeypatch):
    class ConnectTimeout(Exception):
        pass

    async def fails(self, name, arguments):
        raise ExceptionGroup("task group", [ConnectTimeout()])

    monkeypatch.setattr(JiraMcpClient, "_call", fails)
    jira = JiraMcpClient("https://example.atlassian.net", "token")

    with pytest.raises(StoryTrackerError, match=r"^Could not reach Jira through the MCP server: ConnectTimeout$"):
        jira.call("anyTool", {})


def test_a_call_with_a_wait_stops_when_the_server_does_not_answer_in_time(monkeypatch):
    async def never_answers(self, name, arguments):
        await asyncio.sleep(1)

    monkeypatch.setattr(JiraMcpClient, "_call", never_answers)
    jira = JiraMcpClient("https://example.atlassian.net", "token", timeout=0.01)

    with pytest.raises(
        StoryTrackerError, match=r"^Could not reach Jira through the MCP server: no answer in 0\.01 seconds$"
    ):
        jira.call("anyTool", {})
