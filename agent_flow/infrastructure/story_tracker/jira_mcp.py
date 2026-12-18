"""Jira through the Atlassian MCP server: a client that calls its tools by code, and the product backlog read with it."""

import asyncio
import json
from collections.abc import Callable

from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

from agent_flow.application.ports import ProductBacklog, StoryTrackerError, TaskTracker
from agent_flow.domain.sprint_plan import BacklogItem

MCP_URL = "https://mcp.atlassian.com/v2/mcp"
SEARCH_TOOL = "searchJiraIssuesUsingJql"
ISSUE_TOOL = "getJiraIssue"
DONE_CATEGORY = "done"
PAGE_SIZE = 100  # the most the search gives per call
EVIDENCE_VIEW = "evidence"  # the search's view that includes descriptions

CallTool = Callable[[str, dict], dict]  # (tool name, arguments) -> the "data" of its answer


def backlog_jql(project_key: str) -> str:
    """The project's stories that are not done and not in an open or future sprint, in the board's order (rank)."""
    # A story left unfinished in a closed sprint keeps that sprint, so "sprint is EMPTY" alone would miss it.
    return (
        f'project = "{project_key}" AND issuetype = Story AND statusCategory != Done'
        " AND (sprint is EMPTY OR sprint not in (openSprints(), futureSprints())) ORDER BY Rank"
    )


class JiraMcpClient:
    """Calls the tools of the Atlassian MCP server on one Jira site; each call opens its own connection."""

    def __init__(self, site, api_token, call_tool: CallTool | None = None, timeout: float | None = None):
        self.site = site
        self.timeout = timeout  # seconds a call waits for its answer; None leaves the MCP client's own wait
        self._headers = {"Authorization": f"Bearer {api_token}"}
        self._call_tool = call_tool or self._call_mcp

    def call(self, name: str, arguments: dict) -> dict:
        """The "data" of the tool's answer; the site goes as its cloudId."""
        return self._call_tool(name, {"cloudId": self.site, **arguments})

    def _call_mcp(self, name: str, arguments: dict) -> dict:
        try:
            return asyncio.run(answer_within(self.timeout, self._call(name, arguments)))
        except StoryTrackerError:
            raise
        except Exception as error:
            raise StoryTrackerError(f"Could not reach Jira through the MCP server: {error_text(error)}") from error

    async def _call(self, name: str, arguments: dict) -> dict:
        async with create_mcp_http_client(headers=self._headers) as http:
            async with streamable_http_client(MCP_URL, http_client=http) as (read, write, *_):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(name, arguments)
        return answer_data(result.is_error, [getattr(part, "text", "") for part in result.content])


class JiraMcpProductBacklog(ProductBacklog):
    """Read by code: no agent chooses what is read."""

    def __init__(self, jira: JiraMcpClient, project_key, story_points_field):
        self.jira = jira
        self.project_key = project_key
        self.story_points_field = story_points_field

    def items(self) -> list[BacklogItem]:
        items, page_token = [], None
        while True:
            arguments = {
                "jql": backlog_jql(self.project_key),
                "fields": ["summary", "description", self.story_points_field],
                "view": EVIDENCE_VIEW,
                "responseContentFormat": "markdown",
                "maxResults": PAGE_SIZE,
            }
            if page_token:
                arguments["nextPageToken"] = page_token
            data = self.jira.call(SEARCH_TOOL, arguments)
            items += [backlog_item(issue, self.story_points_field) for issue in data.get("issues", [])]
            page_token = data.get("nextPageToken")
            if data.get("isLast", True) or not page_token:
                return items


class JiraMcpTaskTracker(TaskTracker):
    def __init__(self, jira: JiraMcpClient):
        self.jira = jira

    def is_done(self, key: str) -> bool:
        issue = self.jira.call(ISSUE_TOOL, {"issueIdOrKey": key, "fields": ["status"]})
        status = (issue.get("fields") or {}).get("status") or {}
        category = (status.get("statusCategory") or {}).get("name")
        if not isinstance(category, str):
            raise StoryTrackerError(f"Jira did not say the status of {key}")
        return category.lower() == DONE_CATEGORY


def answer_data(is_error: bool, texts: list[str]) -> dict:
    """The "data" object of a tool's JSON answer."""
    text = "\n".join(texts)
    if is_error:
        raise StoryTrackerError(f"Jira answered with an error: {text[:500]}")
    try:
        answer = json.loads(text)
    except ValueError as error:
        raise StoryTrackerError(f"Jira did not answer with JSON: {text[:200]}") from error
    if not isinstance(answer, dict) or not isinstance(answer.get("data"), dict):
        raise StoryTrackerError(f"Jira answered in an unknown shape: {text[:200]}")
    return answer["data"]


def backlog_item(issue: dict, story_points_field: str) -> BacklogItem:
    fields = issue.get("fields") or {}
    return {
        "key": issue["key"],
        "summary": fields.get("summary") or "",
        "description": fields.get("description") or "",
        "story_points": story_points(fields, story_points_field),
    }


def story_points(fields: dict, field_id: str) -> float | None:
    """The MCP gives custom fields by name, each with its id and, when it has one, its value."""
    for custom_field in (fields.get("customFields") or {}).values():
        if isinstance(custom_field, dict) and custom_field.get("id") == field_id:
            value = custom_field.get("value")
            return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    return None


def root_cause(error: BaseException) -> BaseException:
    """The first error inside the groups that the MCP client raises."""
    while isinstance(error, BaseExceptionGroup) and error.exceptions:
        error = error.exceptions[0]
    return error


def error_text(error: BaseException) -> str:
    """The words of the root cause, or its type when it has none (a timeout of the HTTP client)."""
    cause = root_cause(error)
    return str(cause) or type(cause).__name__


async def answer_within(seconds: float | None, work):
    """The work's result; a wait that runs out says how long it was."""
    wait = asyncio.timeout(seconds)
    try:
        async with wait:
            return await work
    except TimeoutError as error:
        if wait.expired():
            raise TimeoutError(f"no answer in {seconds:g} seconds") from error
        raise
