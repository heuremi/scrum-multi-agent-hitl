from pathlib import Path

from agent_flow.agents.developer import prompts
from agent_flow.config import WORKDIR
from agent_flow.shared.git import is_git_root
from agent_flow.shared.opencode import OpenCodeRunner
from agent_flow.shared.ports import AgentResult

CONFIG = Path(__file__).parent / "opencode.json"
PREPARE_REPO_TIMEOUT = 300
PLAN_TIMEOUT = 600
CODE_TIMEOUT = 600
COMMIT_TIMEOUT = 300


class OpenCodeDeveloper:
    def __init__(self, workdir=WORKDIR):
        self.runner = OpenCodeRunner(workdir=workdir, config=CONFIG)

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
