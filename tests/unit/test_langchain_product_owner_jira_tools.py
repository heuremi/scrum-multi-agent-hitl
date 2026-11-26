from agent_flow.application.ports import StoryTrackerError
from agent_flow.infrastructure.agents.product_owner.langchain.jira_tools import make_jira_tools, search_words
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient


def tools(*answers):
    """The tools on a Jira whose calls return the given answers in order (an exception is raised) and are kept."""
    calls = []
    answers = list(answers)

    def call_tool(name, arguments):
        calls.append((name, arguments))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    jira = JiraMcpClient("https://example.atlassian.net", "ana@example.com", "token", call_tool)
    return {tool.name: tool for tool in make_jira_tools(jira, "SCRUM")}, calls


def test_create_story_creates_a_story_in_the_project():
    jira_tools, calls = tools({"id": "10005", "key": "SCRUM-9"})

    result = jira_tools["create_story"].invoke({"summary": "to log in", "description": "As a student..."})

    assert result == "Created SCRUM-9."
    assert calls == [
        (
            "createJiraIssue",
            {
                "cloudId": "https://example.atlassian.net",
                "projectKey": "SCRUM",
                "issueType": "Story",
                "summary": "to log in",
                "description": "As a student...",
            },
        )
    ]


def test_a_refused_or_failed_write_is_text_for_the_agent():
    jira_tools, _ = tools({"error": "INVALID_FIELD_VALUE", "field": "summary"}, StoryTrackerError("401 Unauthorized"))

    refused = jira_tools["create_story"].invoke({"summary": "", "description": "x"})
    failed = jira_tools["create_story"].invoke({"summary": "to log in", "description": "x"})

    assert refused.startswith("Jira did not do it:") and "INVALID_FIELD_VALUE" in refused
    assert failed == "Jira failed: 401 Unauthorized"


def test_update_story_replaces_the_summary_and_the_description():
    jira_tools, calls = tools({"key": "SCRUM-9"})

    result = jira_tools["update_story"].invoke({"key": " SCRUM-9 ", "summary": "to log in with SSO", "description": "New"})

    assert result == "Updated SCRUM-9."
    assert calls[0][0] == "editJiraIssue"
    assert calls[0][1]["issueIdOrKey"] == "SCRUM-9"
    assert calls[0][1]["fields"] == {"summary": "to log in with SSO", "description": "New"}


def test_update_story_does_not_touch_other_projects():
    jira_tools, calls = tools()

    result = jira_tools["update_story"].invoke({"key": "OTHER-1", "summary": "x", "description": "x"})

    assert result == "OTHER-1 is not in the project SCRUM: nothing was changed."
    assert calls == []


def test_find_stories_searches_the_summaries_of_the_project():
    jira_tools, calls = tools(
        {"issues": [{"key": "SCRUM-9", "fields": {"summary": "to log in"}}]},
        {"issues": []},
    )

    found = jira_tools["find_stories"].invoke({"text": "log in"})
    nothing = jira_tools["find_stories"].invoke({"text": "pay"})

    assert found == "SCRUM-9: to log in"
    assert nothing == "No story found."
    assert calls[0][1]["jql"] == 'project = "SCRUM" AND issuetype = Story AND summary ~ "log in" ORDER BY created DESC'


def test_search_words_leaves_out_what_breaks_a_jql_text_search():
    assert search_words('log in: "fast" (SSO)?') == "log in fast SSO"
