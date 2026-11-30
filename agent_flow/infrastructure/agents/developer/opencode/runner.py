import json
import logging
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

from agent_flow.domain.agent_run import AgentResult
from agent_flow.infrastructure.agents.developer.opencode.events import error_message
from agent_flow.infrastructure.platform.git import added_lines, snapshot
from agent_flow.infrastructure.platform.process import kill_process_tree

logger = logging.getLogger(__name__)

QUESTIONS_HEADING = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?(?:questions|preguntas)\s*:?\s*(?:\*\*)?\s*:?\s*$", re.IGNORECASE)
HEADING = re.compile(r"^\s*#{1,6}\s")
LIST_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*\S)")
NO_QUESTIONS = ("none", "n/a", "ninguna", "no questions", "sin preguntas")


class OpenCodeRunner:
    def __init__(self, model, workdir, config=None, extra_env=None, on_event=None):
        self.model = model
        self.workdir = workdir
        self.config = config
        self.extra_env = extra_env or {}
        self.on_event = on_event  # receives each OpenCode event (a dict) while OpenCode works

    def run(self, agent, message, timeout, session_id=None, measure_changes=False):
        """measure_changes compares the files before and after the run, so it is only for the runs that write code."""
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

        before = snapshot(self.workdir) if measure_changes else None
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

        stderr = []
        stderr_reader = threading.Thread(target=lambda: stderr.append(process.stderr.read()), daemon=True)
        stderr_reader.start()
        timed_out = threading.Event()

        def stop():
            timed_out.set()
            kill_process_tree(process)

        timer = threading.Timer(timeout, stop)
        timer.start()
        try:
            stdout = self._read_output(process, message)
        finally:
            timer.cancel()
        stderr_reader.join()

        text, error, session, usage = read_events(stdout)
        session = session or session_id
        changes = code_changes(self.workdir, before, stdout) if before else None
        if timed_out.is_set():
            return self._result(False, f"OpenCode did not finish within {timeout} seconds.", session, usage, changes)
        if process.returncode == 0:
            return self._result(True, text, session, usage, changes)
        return self._result(False, error or "".join(stderr), session, usage, changes)

    def _read_output(self, process, message):
        """Send the message and read the events as OpenCode writes them, until it ends."""
        try:
            process.stdin.write(message)
            process.stdin.close()
        except OSError:  # OpenCode ended before reading the message; its output says why
            pass
        lines = []
        for line in process.stdout:
            lines.append(line)
            self._publish(line)
        process.wait()
        return "".join(lines)

    def _publish(self, line):
        if self.on_event is None:
            return
        try:
            event = json.loads(line)
        except ValueError:
            return
        try:
            self.on_event(event)
        except Exception:  # showing the events must never stop the run
            logger.exception("Could not publish an OpenCode event")

    def _result(self, success, output, session, usage=None, changes=None):
        return AgentResult(
            success=success,
            output=output,
            session=session,
            model=self.model,
            usage=usage,
            questions=read_questions(output),
            changes=changes,
        )


def json_events(stdout):
    for line in (stdout or "").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def read_events(stdout):
    texts, errors, session, usage = [], [], None, None
    for event in json_events(stdout):
        if session is None:
            session = event.get("sessionID")
        if event.get("type") == "text":
            texts.append(event.get("part", {}).get("text", ""))
        elif event.get("type") == "step_finish":
            usage = add_tokens(usage, event.get("part", {}).get("tokens") or {})
        elif event.get("type") == "error":
            errors.append(error_message(event.get("error")))
    return "\n\n".join(texts), "\n".join(errors), session, usage


def code_changes(workdir, before, stdout):
    """What the run wrote and delivered, from its tool events and the files before and after it; None if git fails."""
    after = snapshot(workdir)
    added = added_lines(before, after, workdir) if after else None
    if added is None:
        return None
    written, files = read_edits(stdout)
    edited = {relative_path(file, workdir) for file in files}
    return {
        "written_lines": written,
        "delivered_lines": sum(added.values()),
        "files_changed_by_commands": len(set(added) - edited),
    }


def read_edits(stdout):
    """The lines the agent wrote with its edit and write tools, and the files it wrote them in.

    The edit tool reports the lines it added to each file; the write tool, only the content it wrote.
    """
    written, files = 0, set()
    for event in json_events(stdout):
        part = event.get("part") or {}
        state = part.get("state") or {}
        if event.get("type") != "tool_use" or state.get("status") != "completed":
            continue
        diffs = ((state.get("metadata") or {}).get("metadata") or {}).get("files")
        tool_input = state.get("input") or {}
        if diffs:
            written += sum(diff.get("additions") or 0 for diff in diffs)
            files.update(diff["file"] for diff in diffs if diff.get("file"))
        elif part.get("tool") == "write" and tool_input.get("path"):
            written += len((tool_input.get("content") or "").splitlines())
            files.add(tool_input["path"])
    return written, files


def relative_path(file, workdir):
    """The path as git shows it in the diff: relative to the working directory, with forward slashes."""
    path = Path(file)
    if path.is_absolute():
        try:
            path = path.resolve().relative_to(Path(workdir).resolve())
        except ValueError:
            pass
    return path.as_posix()


def read_questions(text):
    """The items of the last "## Questions" section of the answer, up to the next heading.

    The prompts ask for one item per question, so the nested items belong to the question above them.
    """
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if QUESTIONS_HEADING.match(line)]
    if not starts:
        return []
    questions, level = [], None
    for line in lines[starts[-1] + 1 :]:
        if HEADING.match(line):
            break
        item = LIST_ITEM.match(line)
        if item is None:
            continue
        indent = len(item.group(1).expandtabs())
        level = indent if level is None else level
        if indent == level:
            questions.append(item.group(2).strip())
    return [question for question in questions if question.lower().rstrip(".") not in NO_QUESTIONS]


def add_tokens(usage, tokens):
    """Add the tokens of one OpenCode step (one model call) to the run's total.

    OpenCode already counts each token once: its input leaves out the cache and its output the reasoning.
    """
    usage = usage or {
        "input_tokens": 0,
        "output_tokens": 0,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }
    cache = tokens.get("cache") or {}
    return {
        "input_tokens": usage["input_tokens"] + (tokens.get("input") or 0),
        "output_tokens": usage["output_tokens"] + (tokens.get("output") or 0),
        "reasoning_tokens": usage["reasoning_tokens"] + (tokens.get("reasoning") or 0),
        "cache_read_tokens": usage["cache_read_tokens"] + (cache.get("read") or 0),
        "cache_write_tokens": usage["cache_write_tokens"] + (cache.get("write") or 0),
    }
