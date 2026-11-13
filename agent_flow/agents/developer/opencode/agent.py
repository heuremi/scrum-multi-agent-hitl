from pathlib import Path

from agent_flow.agents.developer import prompts
from agent_flow.config import WORKDIR
from agent_flow.shared.opencode import OpenCodeRunner

CONFIG = Path(__file__).parent / "opencode.json"
PLAN_TIMEOUT = 600
CODE_TIMEOUT = 600
COMMIT_TIMEOUT = 300


class OpenCodeDeveloper:
    def __init__(self, workdir=WORKDIR):
        self.runner = OpenCodeRunner(workdir=workdir, config=CONFIG)

    def plan(self, task, feedback="", session=None):
        message = prompts.plan_message(task, feedback)
        return self.runner.run("plan", message, PLAN_TIMEOUT, session)

    def code(self, task, feedback="", session=None):
        message = prompts.code_message(feedback)
        return self.runner.run("build", message, CODE_TIMEOUT, session)

    def commit(self, session=None):
        message = prompts.commit_message()
        return self.runner.run("build", message, COMMIT_TIMEOUT, session)
