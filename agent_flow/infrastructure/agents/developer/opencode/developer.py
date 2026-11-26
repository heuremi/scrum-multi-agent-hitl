import base64
from pathlib import Path

from agent_flow.application.ports import Developer
from agent_flow.domain.agent_run import AgentResult
from agent_flow.infrastructure.agents.developer.opencode import prompts
from agent_flow.infrastructure.agents.developer.opencode.events import to_agent_event
from agent_flow.infrastructure.agents.developer.opencode.runner import OpenCodeRunner
from agent_flow.infrastructure.platform.git import is_git_root

CONFIG = Path(__file__).parent / "opencode.json"
PREPARE_REPO_TIMEOUT = 300
PLAN_TIMEOUT = 600
CODE_TIMEOUT = 600
COMMIT_TIMEOUT = 300
PLANNING_TIMEOUT = 600
PUBLISH_TIMEOUT = 900


def jira_mcp_env(email, api_token):
    """Environment for the Jira MCP header in opencode.json; empty when the credentials are missing."""
    if not (email and api_token):
        return {}
    return {"JIRA_MCP_AUTH": base64.b64encode(f"{email}:{api_token}".encode()).decode()}


class OpenCodeDeveloper(Developer):
    def __init__(
        self,
        workdir,
        model,
        jira_email=None,
        jira_api_token=None,
        jira_site=None,
        jira_project_key=None,
        on_event=None,
    ):
        env = jira_mcp_env(jira_email, jira_api_token)
        self.on_event = on_event  # receives an AgentEvent for each thing OpenCode does
        publish = self._publish if on_event else None
        self.runner = OpenCodeRunner(model=model, workdir=workdir, config=CONFIG, extra_env=env, on_event=publish)
        # The planning's working directory may be empty, without the project's AGENTS.md, so the site comes from here.
        self.jira_site = jira_site
        self.jira_project_key = jira_project_key

    def prepare_repo(self, task, feedback="", session=None):
        message = prompts.prepare_repo_message(task, feedback, first_turn=session is None)
        return self.runner.run("repo", message, PREPARE_REPO_TIMEOUT, session)

    def plan(self, task, feedback="", session=None):
        message = prompts.plan_message(task, feedback)
        return self.runner.run("plan", message, PLAN_TIMEOUT, session)

    def code(self, task, feedback="", session=None):
        message = prompts.code_message(feedback)
        return self.runner.run("build", message, CODE_TIMEOUT, session)

    def commit(self, session=None):
        if not is_git_root(self.runner.workdir):
            output = f"{self.runner.workdir} is not the root of a Git repository. Nothing was committed."
            return AgentResult(success=False, output=output, session=session, model=self.runner.model)
        message = prompts.commit_message()
        return self.runner.run("build", message, COMMIT_TIMEOUT, session)

    def estimate(self, goal, candidates, capacity, feedback="", session=None):
        message = prompts.estimate_message(goal, candidates, capacity, feedback)
        return self.runner.run("planning", message, PLANNING_TIMEOUT, session)

    def break_down(self, story, story_points, feedback="", session=None):
        message = prompts.break_down_message(story, story_points, feedback)
        return self.runner.run("planning", message, PLANNING_TIMEOUT, session)

    def publish_sprint(self, plan, sprint_name, sprint_start, sprint_end, feedback="", session=None):
        message = prompts.publish_message(
            plan, sprint_name, sprint_start, sprint_end, self.jira_site, self.jira_project_key, feedback
        )
        return self.runner.run("planning", message, PUBLISH_TIMEOUT, session)

    def _publish(self, event):
        if agent_event := to_agent_event(event):
            self.on_event(agent_event)
