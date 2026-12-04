import asyncio
from collections.abc import Callable

from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

from agent_flow.application.ports import Connection, ConnectionNotConfigured
from agent_flow.infrastructure.connections import CHECK_TIMEOUT
from agent_flow.infrastructure.story_tracker.jira_mcp import answer_within, error_text

MCP_URL = "https://api.githubcopilot.com/mcp/"  # the server the Developer's GitHub tools come from

OpenSession = Callable[[str], None]  # (token) -> None; raises if the server does not accept it


class GithubMcpConnection(Connection):
    """GitHub as the Developer reaches it: through the GitHub MCP server, with a personal access token."""

    id = "github"
    name = "GitHub"

    def __init__(self, token: str | None, open_session: OpenSession | None = None):
        self.token = (token or "").strip()
        self._open_session = open_session or open_mcp_session

    def check(self) -> None:
        if not self.token:
            raise ConnectionNotConfigured("GITHUB_PAT is not set in .env.")
        try:
            self._open_session(self.token)
        except Exception as error:
            raise RuntimeError(
                f"Could not connect to GitHub through the MCP server with GITHUB_PAT: {error_text(error)}"
            ) from error


def open_mcp_session(token: str) -> None:
    """The server answers the first message with an error when it does not accept the token."""
    asyncio.run(answer_within(CHECK_TIMEOUT, _list_tools(token)))


async def _list_tools(token: str) -> None:
    headers = {"Authorization": f"Bearer {token}", "X-MCP-Readonly": "true"}
    async with create_mcp_http_client(headers=headers) as http:
        async with streamable_http_client(MCP_URL, http_client=http) as (read, write, *_):
            async with ClientSession(read, write) as session:
                await session.initialize()
                await session.list_tools()
