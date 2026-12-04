import pytest

from agent_flow.application.ports import ConnectionNotConfigured
from agent_flow.infrastructure.connections.github_mcp import GithubMcpConnection


def refuse_to_open(token):
    raise AssertionError("no session should be opened without a token")


def test_it_is_the_github_connection():
    github = GithubMcpConnection("token", lambda token: None)

    assert (github.id, github.name) == ("github", "GitHub")


@pytest.mark.parametrize("token", ["", "   ", None])
def test_without_a_token_it_is_not_configured_and_no_session_is_opened(token):
    github = GithubMcpConnection(token, refuse_to_open)

    with pytest.raises(ConnectionNotConfigured, match=r"^GITHUB_PAT is not set in \.env\.$"):
        github.check()


def test_the_check_opens_a_session_with_the_token():
    opened = []

    GithubMcpConnection("ghp_token", opened.append).check()

    assert opened == ["ghp_token"]


def test_a_session_that_does_not_open_fails_the_check_with_its_cause():
    def open_session(token):
        raise ExceptionGroup("unhandled errors", [ValueError("Server returned an error response")])

    with pytest.raises(RuntimeError) as failure:
        GithubMcpConnection("ghp_token", open_session).check()

    assert str(failure.value) == (
        "Could not connect to GitHub through the MCP server with GITHUB_PAT: Server returned an error response"
    )
