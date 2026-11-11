from agent_flow.agents.developer import prompts
from agent_flow.config import JIRA_SITE
from agent_flow.shared.ports import CodeRunner

PLAN_TIMEOUT = 300
CODE_TIMEOUT = 600


class Developer:
    """Plans and implements a task with a CodeRunner."""

    def __init__(self, code_runner: CodeRunner, jira_site=JIRA_SITE):
        self.code_runner = code_runner
        self.jira_site = jira_site

    def plan(self, task, previous_plan="", feedback="") -> tuple[bool, str]:
        message = prompts.plan_message(task, previous_plan, feedback, self.jira_site)
        return self.code_runner.run("plan", message, PLAN_TIMEOUT)

    def code(self, task, plan, previous_output="", feedback="") -> tuple[bool, str]:
        message = prompts.code_message(task, plan, previous_output, feedback)
        return self.code_runner.run("build", message, CODE_TIMEOUT)
