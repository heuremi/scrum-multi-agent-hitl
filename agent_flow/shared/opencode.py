import json
import os
import shutil
import subprocess
from pathlib import Path

from agent_flow.config import OPENCODE_MODEL, WORKDIR


class OpenCodeRunner:
    def __init__(self, model=OPENCODE_MODEL, workdir=WORKDIR, config=None):
        self.model = model
        self.workdir = workdir
        self.config = config

    def run(self, agent, message, timeout, session_id=None):
        os.makedirs(self.workdir, exist_ok=True)
        opencode = shutil.which("opencode")
        if opencode is None:
            return False, "OpenCode was not found in PATH.", session_id

        env = dict(os.environ)
        if self.config is not None:
            env["OPENCODE_CONFIG"] = str(self.config)
            env["AGENT_FLOW_CONFIG_DIR"] = Path(self.config).parent.as_posix()

        command = [opencode, "run", "--standalone", "--format", "json", "--agent", agent, "--model", self.model]
        if session_id is not None:
            command += ["--session", session_id]

        process = subprocess.Popen(
            command,
            cwd=self.workdir,
            env=env,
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
            stdout, _ = process.communicate()
            _, _, session = read_events(stdout)
            return False, f"OpenCode did not finish within {timeout} seconds.", session or session_id

        text, error, session = read_events(stdout)
        session = session or session_id
        if process.returncode == 0:
            return True, text, session
        return False, error or stderr, session


def read_events(stdout):
    texts, errors, session = [], [], None
    for line in (stdout or "").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if session is None:
            session = event.get("sessionID")
        if event.get("type") == "text":
            texts.append(event.get("part", {}).get("text", ""))
        elif event.get("type") == "error":
            error = event.get("error")
            errors.append(str(error.get("message", error) if isinstance(error, dict) else error))
    return "\n\n".join(texts), "\n".join(errors), session


def kill_process_tree(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    else:
        process.kill()
