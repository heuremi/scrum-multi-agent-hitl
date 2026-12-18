"""The answers follow what the GitHub MCP server returned to read-only calls on 2026-12-17, with made-up data."""

import httpx
import pytest

from agent_flow.application.ports import PullRequestUnreadable
from agent_flow.domain.pull_request import PullRequestState, Review, ReviewState
from agent_flow.infrastructure.code_host.github_mcp import GithubMcpPullRequests, ToolError, parse_address, parse_remote

ADDRESS = "https://github.com/acme/app/pull/1"
MERGED_PULL = {"number": 1, "state": "closed", "merged": True, "draft": False, "html_url": ADDRESS,
               "merged_by": "ana", "head": {"ref": "feat/x", "sha": "c2"}}
APPROVAL = {"id": 7, "state": "APPROVED", "body": "", "user": {"login": "ana"}, "commit_id": "c2",
            "submitted_at": "2026-12-17T10:00:00Z", "author_association": "MEMBER"}


def github(pull=MERGED_PULL, reviews=(APPROVAL,), token="ghp_token", fail=None):
    """A reader whose calls answer pull and reviews; fail maps a method to the error it raises. Calls are kept."""
    calls = []

    def call_tool(name, arguments):
        calls.append((name, arguments))
        if fail and arguments.get("method") in fail:
            raise fail[arguments["method"]]
        return pull if arguments.get("method") == "get" else list(reviews)

    return GithubMcpPullRequests(token, call_tool=call_tool), calls


def unreadable(reader, address=ADDRESS):
    with pytest.raises(PullRequestUnreadable) as failure:
        reader.read(address)
    return str(failure.value)


def test_a_merged_pull_request_is_read_with_its_reviews():
    reader, calls = github()

    state = reader.read(ADDRESS)

    assert state == PullRequestState(
        address=ADDRESS, open=False, merged=True, head_commit="c2",
        reviews=(Review("ana", ReviewState.APPROVED, "c2", "2026-12-17T10:00:00Z", ""),),
    )
    arguments = {"owner": "acme", "repo": "app", "pullNumber": 1}
    assert calls == [("pull_request_read", {"method": "get", **arguments}),
                     ("pull_request_read", {"method": "get_reviews", **arguments})]


def test_an_open_draft_is_read_as_open_and_draft():
    reader, _ = github(pull={**MERGED_PULL, "state": "open", "merged": False, "draft": True}, reviews=())

    state = reader.read(ADDRESS)

    assert (state.open, state.merged, state.draft, state.reviews) == (True, False, True, ())


@pytest.mark.parametrize("state, expected", [
    ("CHANGES_REQUESTED", ReviewState.CHANGES_REQUESTED),
    ("COMMENTED", ReviewState.COMMENTED),
    ("DISMISSED", ReviewState.DISMISSED),
    ("PENDING", ReviewState.PENDING),
])
def test_review_states_are_mapped(state, expected):
    reader, _ = github(reviews=[{**APPROVAL, "state": state, "body": "Rename foo"}])

    (review,) = reader.read(ADDRESS).reviews

    assert (review.state, review.body) == (expected, "Rename foo")


@pytest.mark.parametrize("address", [
    "https://github.com/acme/app/pull/1/",
    "https://github.com/acme/app/pull/1#discussion_r9",
    "https://github.com/acme/app/pull/1/files",
    "http://github.com/acme/app/pull/1",
    "https://www.github.com/acme/app/pull/1",
    "  https://github.com/acme/app/pull/1\n",
])
def test_address_variants_are_read(address):
    assert parse_address(address) == ("acme", "app", 1)


def test_an_address_that_is_not_a_pull_request_is_unreadable():
    reader, calls = github()

    message = unreadable(reader, "https://github.com/acme/app/issues/1")

    assert "https://github.com/acme/app/issues/1" in message and calls == []


@pytest.mark.parametrize("token", ["", "   ", None])
def test_without_a_token_it_is_unreadable_and_says_so(token):
    reader, calls = github(token=token)

    assert "GITHUB_PAT is not set in .env" in unreadable(reader) and calls == []


def test_a_refused_connection_points_to_the_token():
    refused = ExceptionGroup("unhandled errors", [ValueError("Server returned an error response")])
    reader, _ = github(fail={"get": refused})

    message = unreadable(reader)

    assert "GITHUB_PAT" in message and "Server returned an error response" in message


def test_a_connection_that_cannot_be_made_points_to_the_network():
    reader, _ = github(fail={"get": httpx.ConnectError("[Errno 11001] getaddrinfo failed")})

    message = unreadable(reader)

    assert "Could not connect to GitHub" in message and "internet" in message


def test_not_found_says_the_token_cannot_see_it():
    error = ToolError("failed to get pull request: GET https://api.github.com/repos/acme/app/pulls/1: 404 Not Found []")
    reader, _ = github(fail={"get": error})

    message = unreadable(reader)

    assert "acme/app" in message and "cannot see" in message


def test_another_tool_error_is_shown_with_what_to_do():
    error = ToolError("failed to get pull request: 403 Resource not accessible by personal access token")
    reader, _ = github(fail={"get": error})

    message = unreadable(reader)

    assert "403 Resource not accessible" in message
    assert "GITHUB_PAT can read the pull requests of acme/app" in message and "facilitators" in message


def test_a_timeout_says_github_did_not_answer():
    reader, _ = github(fail={"get": TimeoutError("no answer in 30 seconds")})

    assert "did not answer" in unreadable(reader)


@pytest.mark.parametrize("pull", [
    {"state": "closed", "head": {"sha": "c2"}},  # no merged
    {"state": "closed", "merged": "yes", "head": {"sha": "c2"}},
    {"state": "gone", "merged": False, "head": {"sha": "c2"}},
    {"state": "open", "merged": False},  # no head
    ["not", "an", "object"],
])
def test_an_unexpected_shape_is_unreadable(pull):
    reader, _ = github(pull=pull)

    assert "shape" in unreadable(reader)


@pytest.mark.parametrize("reviews", [
    [{"state": "APPROVED"}],
    [{**APPROVAL, "state": "LIKED"}],
    [{**APPROVAL, "state": None}],
    [{**APPROVAL, "user": None}],
    "not a list",
])
def test_reviews_in_an_unexpected_shape_make_it_unreadable(reviews):
    reader, _ = github(reviews=reviews)

    assert "shape" in unreadable(reader)


def test_reviews_that_cannot_be_read_make_it_unreadable_even_if_merged():
    reader, _ = github(fail={"get_reviews": ToolError("boom")})

    assert "boom" in unreadable(reader)


OPEN_PULL = {**MERGED_PULL, "state": "open", "merged": False, "html_url": ADDRESS}


def lister(answer, token="ghp_token"):
    calls = []

    def call_tool(name, arguments):
        calls.append((name, arguments))
        if isinstance(answer, Exception):
            raise answer
        return answer

    return GithubMcpPullRequests(token, call_tool=call_tool), calls


@pytest.mark.parametrize("url", [
    "https://github.com/acme/app.git",
    "https://github.com/acme/app",
    "https://github.com/acme/app/",
    "git@github.com:acme/app.git",
    "https://user@github.com/acme/app",
    "ssh://git@github.com/acme/app.git",
    "https://GitHub.com/acme/app.git",
])
def test_remote_forms_are_read(url):
    assert parse_remote(url) == ("acme", "app")


@pytest.mark.parametrize("url", ["https://gitlab.com/acme/app.git", "/home/acme/app"])
def test_a_remote_that_is_not_on_github_is_named_with_what_to_do(url):
    reader, calls = lister([])

    with pytest.raises(PullRequestUnreadable) as failure:
        reader.open_for_branch(url, "feat/x")

    message = str(failure.value)
    assert url in message and "git remote get-url origin" in message and "facilitators" in message
    assert calls == []


def test_a_working_directory_without_origin_says_so():
    with pytest.raises(PullRequestUnreadable, match="has no origin") as failure:
        lister([])[0].open_for_branch("", "feat/x")

    assert "facilitators" in str(failure.value)


def test_the_open_pull_request_of_the_branch_is_found():
    reader, calls = lister([OPEN_PULL])

    state = reader.open_for_branch("https://github.com/acme/app.git", "feat/x")

    assert state == PullRequestState(address=ADDRESS, open=True, merged=False, head_commit="c2")
    assert calls == [("list_pull_requests", {"owner": "acme", "repo": "app", "head": "acme:feat/x", "state": "open"})]


def test_no_open_pull_request_is_none():
    assert lister([])[0].open_for_branch("https://github.com/acme/app.git", "feat/x") is None


def test_a_lookup_that_fails_says_why():
    reader, _ = lister(ToolError("failed to list pull requests: GET ...: 404 Not Found []"))

    with pytest.raises(PullRequestUnreadable, match="acme/app does not exist, or GITHUB_PAT cannot see it"):
        reader.open_for_branch("https://github.com/acme/app.git", "feat/x")


@pytest.mark.parametrize("answer", [{"items": []}, [{"state": "open"}], [{**OPEN_PULL, "html_url": None}]])
def test_a_lookup_in_an_unexpected_shape_is_unreadable(answer):
    with pytest.raises(PullRequestUnreadable, match="shape"):
        lister(answer)[0].open_for_branch("https://github.com/acme/app.git", "feat/x")


def test_a_lookup_without_a_token_is_unreadable():
    with pytest.raises(PullRequestUnreadable, match="GITHUB_PAT is not set"):
        lister([], token="")[0].open_for_branch("https://github.com/acme/app.git", "feat/x")
