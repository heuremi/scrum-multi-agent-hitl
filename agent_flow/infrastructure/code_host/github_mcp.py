"""Pull requests read by code through the GitHub MCP server: no agent decides what they say."""

import asyncio
import json
import re
from collections.abc import Callable

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

from agent_flow.application.ports import PullRequests, PullRequestUnreadable
from agent_flow.domain.pull_request import PullRequestState, Review, ReviewState
from agent_flow.infrastructure.connections.github_mcp import MCP_URL
from agent_flow.infrastructure.story_tracker.jira_mcp import answer_within, error_text, root_cause

READ_TIMEOUT = 30  # seconds each call waits for GitHub
READ_TOOL = "pull_request_read"
ADDRESS = re.compile(r"https?://(?:www\.)?github\.com/([^/\s]+)/([^/\s]+)/pull/(\d+)(?:[/?#]\S*)?")

NO_TOKEN = "GITHUB_PAT is not set in .env: add it and restart the app."
SHAPE = "GitHub answered in a shape the app does not understand: tell the facilitators."

CallTool = Callable[[str, dict], object]  # (tool name, arguments) -> the JSON of its answer; raises ToolError


class ToolError(Exception):
    """The tool answered with an error; the message is its text."""


class GithubMcpPullRequests(PullRequests):
    def __init__(self, token: str | None, call_tool: CallTool | None = None, timeout: float = READ_TIMEOUT):
        self.token = (token or "").strip()
        self.timeout = timeout
        self._call_tool = call_tool or self._call_mcp

    def read(self, address: str) -> PullRequestState:
        if not self.token:
            raise PullRequestUnreadable(NO_TOKEN)
        owner, repo, number = parse_address(address)
        arguments = {"owner": owner, "repo": repo, "pullNumber": number}
        subject = (f"{owner}/{repo}", number)
        pull = self._ask(READ_TOOL, {"method": "get", **arguments}, subject)
        reviews = self._ask(READ_TOOL, {"method": "get_reviews", **arguments}, subject)
        try:
            return pull_request_state(address.strip(), pull, reviews)
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise PullRequestUnreadable(SHAPE) from error

    def _ask(self, name: str, arguments: dict, subject: str):
        try:
            return self._call_tool(name, arguments)
        except Exception as error:
            raise PullRequestUnreadable(failure_message(error, subject)) from error

    def _call_mcp(self, name: str, arguments: dict):
        text = asyncio.run(answer_within(self.timeout, self._session_call(name, arguments)))
        try:
            return json.loads(text)
        except ValueError as error:
            raise UnexpectedAnswer(text) from error

    async def _session_call(self, name: str, arguments: dict) -> str:
        headers = {"Authorization": f"Bearer {self.token}", "X-MCP-Readonly": "true"}
        async with create_mcp_http_client(headers=headers) as http:
            async with streamable_http_client(MCP_URL, http_client=http) as (read, write, *_):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(name, arguments)
        text = "".join(getattr(part, "text", "") for part in result.content)
        if result.is_error:
            raise ToolError(text)
        return text


class UnexpectedAnswer(Exception):
    """The tool's answer is not JSON."""


def parse_address(address: str) -> tuple[str, str, int]:
    """(owner, repository, number) of a pull request's address."""
    match = ADDRESS.fullmatch(address.strip())
    if not match:
        raise PullRequestUnreadable(f"The address of the pull request cannot be read: {address.strip()}.")
    return match[1], match[2], int(match[3])


def failure_message(error: BaseException, subject: tuple[str, int]) -> str:
    repository, number = subject
    cause = root_cause(error)
    if isinstance(cause, ToolError):
        if "404" in str(cause):
            return (
                f"GitHub says {repository} pull request #{number} does not exist, or GITHUB_PAT cannot see it: "
                "check that the token was created for that repository."
            )
        return (
            f"GitHub answered with an error: {str(cause)[:300]}\nCheck that GITHUB_PAT can read the pull requests of"
            f" {repository}, or try again later; tell the facilitators if it keeps failing."
        )
    if isinstance(cause, UnexpectedAnswer):
        return SHAPE
    if isinstance(cause, (TimeoutError, httpx.TimeoutException)):
        return f"GitHub did not answer in time ({error_text(error)}): check the internet connection and try again."
    if isinstance(cause, (httpx.TransportError, OSError)):
        return f"Could not connect to GitHub ({error_text(error)}): check the internet connection and try again."
    return (
        f"GitHub refused the connection ({error_text(error)}). The most likely cause is a wrong or expired "
        "GITHUB_PAT: check it in .env and restart the app."
    )


def pull_request_state(address: str, pull, reviews) -> PullRequestState:
    """Raises KeyError, TypeError or ValueError when the answers are not in the shape the server gives."""
    state = pull["state"]
    if state not in ("open", "closed") or not isinstance(pull["merged"], bool):
        raise ValueError(f"unexpected pull request: state {state!r}, merged {pull['merged']!r}")
    if not isinstance(reviews, list):
        raise TypeError("the reviews are not a list")
    return PullRequestState(
        address=address,
        open=state == "open",
        merged=pull["merged"],
        head_commit=text_field(pull["head"]["sha"]),
        reviews=tuple(review_from(review) for review in reviews),
        draft=bool(pull.get("draft")),
    )


def review_from(review) -> Review:
    return Review(
        reviewer=text_field(review["user"]["login"]),
        state=ReviewState(review["state"].lower()),
        commit=text_field(review["commit_id"]),
        submitted_at=review.get("submitted_at") or "",
        body=review.get("body") or "",
    )


def text_field(value) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"expected text, got {value!r}")
    return value
