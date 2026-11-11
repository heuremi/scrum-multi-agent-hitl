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
        if opencode is None:
            return False, "OpenCode was not found in PATH."

        process = subprocess.Popen(
            [opencode, "run", "--standalone", "--agent", agent, "--model", self.model],
            cwd=self.workdir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        try:
            stdout, stderr = process.communicate(message, timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_process_tree(process)
            process.communicate()
            return False, f"OpenCode did not finish within {timeout} seconds."

        if process.returncode == 0:
            return True, stdout
        return False, stderr


def kill_process_tree(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    else:
        process.kill()
