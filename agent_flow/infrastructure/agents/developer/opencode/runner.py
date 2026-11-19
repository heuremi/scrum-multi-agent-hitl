import json
import os
import shutil
import subprocess
from pathlib import Path

from agent_flow.domain.agent_run import AgentResult
from agent_flow.infrastructure.platform.process import kill_process_tree


class OpenCodeRunner:
    def __init__(self, model, workdir, config=None, extra_env=None):
        self.model = model
        self.workdir = workdir
        self.config = config
        self.extra_env = extra_env or {}

    def run(self, agent, message, timeout, session_id=None):
        os.makedirs(self.workdir, exist_ok=True)
        opencode = shutil.which("opencode")
        if opencode is None:
            return self._result(False, "OpenCode was not found in PATH.", session_id)

        env = {**os.environ, **self.extra_env}
        env.pop("PWD", None)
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
            _, _, session, usage = read_events(stdout)
            return self._result(False, f"OpenCode did not finish within {timeout} seconds.", session or session_id, usage)

        text, error, session, usage = read_events(stdout)
        session = session or session_id
        if process.returncode == 0:
            return self._result(True, text, session, usage)
        return self._result(False, error or stderr, session, usage)

    def _result(self, success, output, session, usage=None):
        return AgentResult(success=success, output=output, session=session, model=self.model, usage=usage)


def read_events(stdout):
    texts, errors, session, usage = [], [], None, None
    for line in (stdout or "").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if session is None:
            session = event.get("sessionID")
        if event.get("type") == "text":
            texts.append(event.get("part", {}).get("text", ""))
        elif event.get("type") == "step_finish":
            usage = add_tokens(usage, event.get("part", {}).get("tokens") or {})
        elif event.get("type") == "error":
            error = event.get("error")
            errors.append(str(error.get("message", error) if isinstance(error, dict) else error))
    return "\n\n".join(texts), "\n".join(errors), session, usage


def add_tokens(usage, tokens):
    """Add the tokens of one OpenCode step (one model call) to the run's total."""
    usage = usage or {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "cache_read_tokens": 0}
    cache = tokens.get("cache") or {}
    return {
        "input_tokens": usage["input_tokens"] + (tokens.get("input") or 0),
        "output_tokens": usage["output_tokens"] + (tokens.get("output") or 0),
        "reasoning_tokens": usage["reasoning_tokens"] + (tokens.get("reasoning") or 0),
        "cache_read_tokens": usage["cache_read_tokens"] + (cache.get("read") or 0),
    }
