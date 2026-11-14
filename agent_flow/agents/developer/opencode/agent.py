import subprocess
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
        if not is_git_root(self.runner.workdir):
            return False, f"{self.runner.workdir} is not the root of a Git repository. Nothing was committed.", session
        message = prompts.commit_message()
        return self.runner.run("build", message, COMMIT_TIMEOUT, session)


def is_git_root(path):
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True, encoding="utf-8")
    return result.returncode == 0 and Path(result.stdout.strip()).resolve() == Path(path).resolve()
