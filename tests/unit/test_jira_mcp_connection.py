import pytest

from agent_flow.application.ports import StoryTrackerError
from agent_flow.infrastructure.connections.jira_mcp import JiraMcpConnection
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient


def connection(call_tool):
    jira = JiraMcpClient("https://example.atlassian.net", "ana@example.com", "token", call_tool)
    return JiraMcpConnection(jira, "SCRUM")


def test_it_is_the_jira_connection():
    jira = connection(lambda name, arguments: {})

    assert (jira.id, jira.name) == ("jira", "Jira")


def test_the_check_searches_one_issue_of_the_project():
    calls = []

    def call_tool(name, arguments):
        calls.append((name, arguments))
        return {"isLast": True, "issues": [{"key": "SCRUM-1"}]}

    connection(call_tool).check()

    assert calls == [
        (
            "searchJiraIssuesUsingJql",
            {
                "cloudId": "https://example.atlassian.net",
                "jql": 'project = "SCRUM"',
                "fields": ["summary"],
                "maxResults": 1,
            },
        )
    ]


def test_a_project_without_issues_passes_the_check():
    connection(lambda name, arguments: {"isLast": True, "issues": []}).check()


def test_an_error_of_jira_comes_out_of_the_check_as_it_is():
    def call_tool(name, arguments):
        raise StoryTrackerError("Jira answered with an error: no access to the project")

    with pytest.raises(StoryTrackerError, match="no access to the project"):
        connection(call_tool).check()
