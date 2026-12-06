import logging
import re
import sys
from dataclasses import replace
from pathlib import Path

import agent_flow
from agent_flow.application.ports import Developer
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.definition_of_done import DEFINITION_OF_DONE_FILE
from agent_flow.domain.development import DevelopmentEvent, EventKind
from agent_flow.domain.pull_request import PullRequestVerdict
from agent_flow.infrastructure.agents.developer.opencode import prompts
from agent_flow.infrastructure.agents.developer.opencode.events import to_development_event
from agent_flow.infrastructure.agents.developer.opencode.runner import OpenCodeRunner
from agent_flow.infrastructure.platform.git import current_branch, default_branch, is_git_root

logger = logging.getLogger(__name__)

CONFIG = Path(__file__).parent / "opencode.json"
PREPARE_REPO_TIMEOUT = 300
PLAN_TIMEOUT = 600
CODE_TIMEOUT = 600
COMMIT_TIMEOUT = 300
CHECK_TIMEOUT = 300
PLANNING_TIMEOUT = 600
PUBLISH_TIMEOUT = 900


def jira_mcp_env(api_token):
    """Environment for the Jira MCP header in opencode.json; empty without the key."""
    return {"JIRA_MCP_AUTH": api_token} if api_token else {}


def zai_env(api_key):
    """Environment for OpenCode's built-in zai provider, which reads its key from ZHIPU_API_KEY; empty without the key."""
    return {"ZHIPU_API_KEY": api_key} if api_key else {}


# "Pull request: <address of an opened pull request>", allowing Markdown around it: bullets, bold, code, <...>, [..](..).
PULL_REQUEST_LINE = re.compile(
    r"[\s>*_`-]*pull request:[\s*_`<\[]*(https?://[^\s<>`()\[\]]+/pull/\d+)(?:\]\([^)]*\))?[\s>*_`.,;:]*",
    re.IGNORECASE,
)


def pull_request_from(reply):
    """The address in the "Pull request: <address>" line that ends a delivery's reply; None without that line."""
    found = PULL_REQUEST_LINE.fullmatch(last_line(reply))
    return found.group(1) if found else None


# "Pull request review: <verdict in words>", allowing Markdown around it: bullets, bold, code and a final period.
REVIEW_LINE = re.compile(r"[\s>*_`-]*pull request review:[\s*_`]*([a-z ]+?)[\s*_`.]*", re.IGNORECASE)
VERDICTS = {verdict.value.replace("_", " "): verdict for verdict in PullRequestVerdict}


def verdict_from(reply):
    """The verdict in the "Pull request review: <verdict>" line that ends a check's reply; pending without that line."""
    found = REVIEW_LINE.fullmatch(last_line(reply))
    return VERDICTS.get(found.group(1).lower(), PullRequestVerdict.PENDING) if found else PullRequestVerdict.PENDING


def last_line(reply):
    """The last line with text, also when it only closes a code block."""
    lines = [line.strip() for line in reply.splitlines() if line.strip().strip("`")]
    return lines[-1] if lines else ""


class OpenCodeDeveloper(Developer):
    def __init__(
        self,
        workdir,
        model,
        zai_api_key=None,
        jira_api_token=None,
        jira_site=None,
        jira_project_key=None,
        on_event=None,
    ):
        env = {
            **zai_env(zai_api_key),
            **jira_mcp_env(jira_api_token),
            "AGENT_FLOW_DEFINITION_OF_DONE": DEFINITION_OF_DONE_FILE.as_posix(),
            "AGENT_FLOW_PYTHON": Path(sys.executable).as_posix(),
            "AGENT_FLOW_ROOT": Path(agent_flow.__file__).resolve().parents[1].as_posix(),
            "GIT_TERMINAL_PROMPT": "0",  # a push without credentials fails instead of waiting for a password
            "GCM_INTERACTIVE": "never",  # the same for Git Credential Manager's window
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
        branch, base = current_branch(self.runner.workdir), default_branch(self.runner.workdir)
        if not branch or branch == base:
            output = f"The working directory is on {branch or 'no branch'}, not on the task's branch. Nothing was delivered."
            return AgentResult(success=False, output=output, session=session, model=self.runner.model)
        result = self.runner.run("deliver", prompts.commit_message(base), COMMIT_TIMEOUT, session)
        address = pull_request_from(result.output) if result.success else None
        return replace(result, success=address is not None, pull_request=address)

    def check_pull_request(self, task, pull_request, session=None):
        self._started("check_pull_request")
        message = prompts.check_pull_request_message(task, pull_request)
        result = self.runner.run("review_check", message, CHECK_TIMEOUT, session)
        return replace(result, verdict=verdict_from(result.output) if result.success else PullRequestVerdict.PENDING)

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
