import json
import re

from langchain.tools import tool

from agent_flow.application.ports import StoryTrackerError
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient

STORY = "Story"
MAX_FOUND = 20
JQL_RESERVED = re.compile(r'[+\-&|!(){}\[\]^~*?\\:"]') 


def make_jira_tools(jira: JiraMcpClient, project_key: str) -> list:
    @tool(parse_docstring=True)
    def find_stories(text: str) -> str:
        """Find the stories of the project whose summary has these words.

        Args:
            text: Words of the summary of the story you look for.
        """
        jql = f'project = "{project_key}" AND issuetype = {STORY} AND summary ~ "{search_words(text)}" ORDER BY created DESC'
        try:
            data = jira.call("searchJiraIssuesUsingJql", {"jql": jql, "fields": ["summary"], "maxResults": MAX_FOUND})
        except StoryTrackerError as error:
            return f"The search failed: {error}"
        found = [f"{issue['key']}: {(issue.get('fields') or {}).get('summary', '')}" for issue in data.get("issues", [])]
        return "\n".join(found) or "No story found."

    @tool(parse_docstring=True)
    def create_story(summary: str, description: str) -> str:
        """Create a story in the project and return its key.

        Args:
            summary: The summary of the story.
            description: The description of the story, in markdown.
        """
        arguments = {"projectKey": project_key, "issueType": STORY, "summary": summary, "description": description}
        return write(jira, "createJiraIssue", arguments, lambda data: f"Created {data.get('key')}.")

    @tool(parse_docstring=True)
    def update_story(key: str, summary: str, description: str) -> str:
        """Replace the summary and the description of a story of the project.

        Args:
            key: The key of the story, for example SCRUM-12.
            summary: The new summary.
            description: The new description, in markdown.
        """
        key = key.strip()
        if not key.upper().startswith(f"{project_key.upper()}-"):
            return f"{key} is not in the project {project_key}: nothing was changed."
        arguments = {"issueIdOrKey": key, "fields": {"summary": summary, "description": description}}
        return write(jira, "editJiraIssue", arguments, lambda data: f"Updated {key}.")

    return [find_stories, create_story, update_story]


def write(jira: JiraMcpClient, tool_name: str, arguments: dict, done) -> str:
    """What the agent reads after a write: what was done, or why Jira did not do it."""
    try:
        data = jira.call(tool_name, arguments)
    except StoryTrackerError as error:
        return f"Jira failed: {error}"
    if data.get("error"):
        return "Jira did not do it: " + json.dumps(data, ensure_ascii=False)[:500]
    return done(data)


def search_words(text: str) -> str:
    return " ".join(JQL_RESERVED.sub(" ", text).split())
