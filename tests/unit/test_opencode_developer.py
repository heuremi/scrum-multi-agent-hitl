import base64

from agent_flow.infrastructure.agents.developer.opencode.developer import jira_mcp_env


def test_jira_mcp_env_encodes_the_credentials():
    env = jira_mcp_env("ana@example.com", "token")
    assert base64.b64decode(env["JIRA_MCP_AUTH"]).decode() == "ana@example.com:token"


def test_jira_mcp_env_is_empty_without_credentials():
    assert jira_mcp_env(None, "token") == {}
    assert jira_mcp_env("ana@example.com", "") == {}
