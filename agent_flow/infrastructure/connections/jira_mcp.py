from agent_flow.application.ports import Connection
from agent_flow.infrastructure.story_tracker.jira_mcp import SEARCH_TOOL, JiraMcpClient


class JiraMcpConnection(Connection):
    """Jira as the agents reach it: through the Atlassian MCP server, on one project."""

    id = "jira"
    name = "Jira"

    def __init__(self, jira: JiraMcpClient, project_key: str):
        self.jira = jira
        self.project_key = project_key

    def check(self) -> None:
        """A search of one issue proves the token works and reaches the project."""
        self.jira.call(SEARCH_TOOL, {"jql": f'project = "{self.project_key}"', "fields": ["summary"], "maxResults": 1})
