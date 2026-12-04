import base64
import logging
import sys
from dataclasses import replace
from pathlib import Path

import agent_flow
from agent_flow.application.ports import Developer
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.definition_of_done import DEFINITION_OF_DONE_FILE
from agent_flow.domain.development import DevelopmentEvent, EventKind
from agent_flow.infrastructure.agents.developer.opencode import prompts
from agent_flow.infrastructure.agents.developer.opencode.events import to_development_event
from agent_flow.infrastructure.agents.developer.opencode.runner import OpenCodeRunner
from agent_flow.infrastructure.platform.git import head, is_git_root

logger = logging.getLogger(__name__)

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
        env = {
            **jira_mcp_env(jira_email, jira_api_token),
            "AGENT_FLOW_DEFINITION_OF_DONE": DEFINITION_OF_DONE_FILE.as_posix(),
            "AGENT_FLOW_PYTHON": Path(sys.executable).as_posix(),
            "AGENT_FLOW_ROOT": Path(agent_flow.__file__).resolve().parents[1].as_posix(),
        }
        self.on_event = on_event  # receives a DevelopmentEvent when a step starts and for each thing OpenCode does
        publish = self._publish if on_event else None
        self.runner = OpenCodeRunner(model=model, workdir=workdir, config=CONFIG, extra_env=env, on_event=publish)
        # The planning's working directory may be empty, without the project's AGENTS.md, so the site comes from here.
        self.jira_site = jira_site
        self.jira_project_key = jira_project_key

    def prepare_repo(self, task, feedback="", session=None):
        self._started("prepare_repo")
        message = prompts.prepare_repo_message(task, feedback, first_turn=session is None)
        return self.runner.run("repo", message, PREPARE_REPO_TIMEOUT, session)

    def plan(self, task, feedback="", session=None, answers=None, questions_left=0):
        self._started("plan")
        message = prompts.answers_message("plan", answers) if answers else prompts.plan_message(task, feedback)
        return self.runner.run("plan", message, PLAN_TIMEOUT, session, questions_left=questions_left)

    def code(self, task, feedback="", session=None, answers=None, questions_left=0):
        self._started("code")
        message = prompts.answers_message("code", answers) if answers else prompts.code_message(feedback)
        return self.runner.run("build", message, CODE_TIMEOUT, session, measure_changes=True, questions_left=questions_left)

    def commit(self, session=None):
        self._started("commit")
        if not is_git_root(self.runner.workdir):
            output = f"{self.runner.workdir} is not the root of a Git repository. Nothing was committed."
            return AgentResult(success=False, output=output, session=session, model=self.runner.model)
        before = head(self.runner.workdir)
        result = self.runner.run("build", prompts.commit_message(), COMMIT_TIMEOUT, session)
        return replace(result, success=head(self.runner.workdir) != before)

    def estimate(self, goal, candidates, capacity, feedback="", session=None, answers=None, questions_left=0):
        if answers:
            answer_format = prompts.selection_format([item["key"] for item in candidates])
            message = prompts.answers_message("estimate", answers, answer_format)
        else:
            message = prompts.estimate_message(goal, candidates, capacity, feedback)
        return self.runner.run("planning", message, PLANNING_TIMEOUT, session, questions_left=questions_left)

    def break_down(self, story, story_points, feedback="", session=None, answers=None, questions_left=0):
        if answers:
            message = prompts.answers_message("break_down", answers, prompts.TASKS_FORMAT)
        else:
            message = prompts.break_down_message(story, story_points, feedback)
        return self.runner.run("planning", message, PLANNING_TIMEOUT, session, questions_left=questions_left)

    def publish_sprint(self, plan, sprint_name, sprint_start, sprint_end, feedback="", session=None):
        message = prompts.publish_message(
            plan, sprint_name, sprint_start, sprint_end, self.jira_site, self.jira_project_key, feedback
        )
        return self.runner.run("planning", message, PUBLISH_TIMEOUT, session)

    def _started(self, action):
        if self.on_event is None:
            return
        try:
            self.on_event(DevelopmentEvent(EventKind.RUN, action))
        except Exception:  # showing the events must never stop the run
            logger.exception("Could not publish the start of %s", action)

    def _publish(self, event):
        if development_event := to_development_event(event):
            self.on_event(development_event)
