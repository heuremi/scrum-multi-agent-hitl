import os
import shutil
import subprocess

from agent_flow.config import OPENCODE_MODEL, WORKDIR


class OpenCodeRunner:
    def __init__(self, model=OPENCODE_MODEL, workdir=WORKDIR):
        self.model = model
        self.workdir = workdir

    def run(self, agent, message, timeout):
        os.makedirs(self.workdir, exist_ok=True)
        opencode = shutil.which("opencode")
        process = subprocess.run(
            [opencode, "run", "--agent", agent, "--model", self.model],
            input=message,
            cwd=self.workdir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

        if process.returncode == 0:
            return True, process.stdout
        return False, process.stderr
