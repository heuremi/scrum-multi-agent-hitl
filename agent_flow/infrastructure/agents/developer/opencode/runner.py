import difflib
import json
import logging
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

from agent_flow.domain.agent_run import AgentResult
from agent_flow.infrastructure.agents.developer.opencode.ask_human import QUESTIONS_LEFT_ENV, sent_questions
from agent_flow.infrastructure.agents.developer.opencode.events import error_message
from agent_flow.infrastructure.platform.git import added_lines, file_at, ignored, snapshot
from agent_flow.infrastructure.platform.process import kill_process_tree, start_process

logger = logging.getLogger(__name__)

QUESTIONS_HEADING = re.compile(r"^\s*#{1,6}\s+(?:\d+[.)]?\s+)?(?:[\w-]+\s+)?(?:questions|preguntas)\b.*$", re.IGNORECASE)
QUESTIONS_LABEL = re.compile(r"^\s*(?:\*\*)?(?:questions|preguntas)\s*:?\s*(?:\*\*)?\s*:?\s*$", re.IGNORECASE)
HEADING = re.compile(r"^\s*#{1,6}\s")
BOLD_LABEL = re.compile(r"^\s*\*\*[^*]+\*\*\s*:?\s*$")
LIST_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*\S)")
NO_QUESTIONS = re.compile(r"^(?:none|n/a|ninguna|no (?:new |further |more |open )?questions|sin preguntas)\b", re.IGNORECASE)


class OpenCodeRunner:
    def __init__(self, model, workdir, config=None, extra_env=None, on_event=None):
        self.model = model
        self.workdir = workdir
        self.config = config
        self.extra_env = extra_env or {}
        self.on_event = on_event  # receives each OpenCode event (a dict) while OpenCode works

    def run(self, agent, message, timeout, session_id=None, measure_changes=False, questions_left=0):
        """measure_changes compares the files before and after the run, so it is only for the runs that write code."""
        os.makedirs(self.workdir, exist_ok=True)
        opencode = shutil.which("opencode")
        if opencode is None:
            return self._result(False, "OpenCode was not found in PATH.", session_id)

        env = {**os.environ, **self.extra_env}
        env.pop("PWD", None)
        env[QUESTIONS_LEFT_ENV] = str(questions_left)
        if self.config is not None:
            env["OPENCODE_CONFIG"] = str(self.config)
            env["AGENT_FLOW_CONFIG_DIR"] = Path(self.config).parent.as_posix()

        command = [opencode, "run", "--standalone", "--format", "json", "--agent", agent, "--model", self.model]
        if session_id is not None:
            command += ["--session", session_id]

        before = snapshot_before(self.workdir) if measure_changes else None
        process = start_process(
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
        cut = threading.Event()

        def stop():
            timed_out.set()
            kill_process_tree(process)

        timer = threading.Timer(timeout, stop)
        timer.start()
        try:
            stdout, asked = self._read_output(process, message, cut)
        finally:
            timer.cancel()
        stderr_reader.join()

        text, error, session, usage = read_events(stdout)
        session = session or session_id
        changes = code_changes(self.workdir, before, stdout) if before else None
        if timed_out.is_set():
            return self._result(False, f"OpenCode did not finish within {timeout} seconds.", session, usage, changes)
        if cut.is_set():
            return self._result(True, text, session, usage, changes, pending_questions=asked)
        if process.returncode == 0:
            return self._result(True, text, session, usage, changes, pending_questions=asked or [])
        return self._result(False, error or "".join(stderr), session, usage, changes)

    def _read_output(self, process, message, cut):
        """Send the message and read the events until OpenCode ends, cutting it after the step that asked the human."""
        try:
            process.stdin.write(message)
            process.stdin.close()
        except OSError:  # OpenCode ended before reading the message; its output says why
            pass
        lines, asked = [], None
        for line in process.stdout:
            lines.append(line)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            self._publish(event)
            if not isinstance(event, dict):
                continue
            if not asked:
                asked = sent_questions(event)
            elif event.get("type") == "step_finish" and not cut.is_set():
                kill_process_tree(process)
                cut.set()
        process.wait()
        return "".join(lines), asked

    def _publish(self, event):
        if self.on_event is None:
            return
        try:
            self.on_event(event)
        except Exception:  # showing the events must never stop the run
            logger.exception("Could not publish an OpenCode event")

    def _result(self, success, output, session, usage=None, changes=None, pending_questions=None):
        return AgentResult(
            success=success,
            output=output,
            session=session,
            model=self.model,
            usage=usage,
            questions=read_questions(output),
            changes=changes,
            pending_questions=pending_questions or [],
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


def snapshot_before(workdir):
    """The files before a run that writes code; None when they cannot be compared after it."""
    try:
        before = snapshot(workdir)
    except Exception:
        logger.exception("Could not take the files of %s before the run", workdir)
        return None
    if before is None:
        logger.warning("The rework is not measured: %s is not the root of a Git repository, or git failed", workdir)
    return before


def code_changes(workdir, before, stdout):
    """The lines the run wrote with its tools and how many it reworked, comparing the files before and after it.

    A file git ignores or treats as binary is left out, since the diff cannot show it. None if measuring fails:
    it must never stop the step.
    """
    try:
        after = snapshot(workdir)
        added = added_lines(before, after, workdir) if after else None
        if added is None:
            logger.warning("Could not compare the files of %s before and after the run", workdir)
            return None
        written = read_edits(stdout, workdir, lambda file: file_at(before, file, workdir))
        left_out = ignored(list(written), workdir) | {file for file in written if file in added and added[file] is None}
        measured = {file: lines for file, lines in written.items() if file not in left_out}
        grown = {file for file, lines in measured.items() if (added.get(file) or 0) > lines}
        return {
            "written_lines": sum(measured.values()),
            "reworked_lines": sum(max(0, lines - (added.get(file) or 0)) for file, lines in measured.items()),
            "files_changed_by_commands": len((set(added) - set(written)) | grown),
        }
    except Exception:
        logger.exception("Could not measure the code changes of the run in %s", workdir)
        return None


def read_edits(stdout, workdir, original):
    """The lines the agent wrote in each file of the workdir with its edit and write tools, by path relative to it.

    The edit tool reports the lines it added. The write tool only gives the new content, so it is compared with the
    content it replaced: the last write of that file in the run, or original(file), the file before the run.
    The files outside the workdir, like a script the agent writes elsewhere to try its code, are not delivered code.
    """
    written, contents = {}, {}
    for event in json_events(stdout):
        part = event.get("part")
        state = part.get("state") if isinstance(part, dict) else None
        if event.get("type") != "tool_use" or not isinstance(state, dict) or state.get("status") != "completed":
            continue
        tool_input = state.get("input") if isinstance(state.get("input"), dict) else {}
        if part.get("tool") == "write":
            file, content = tool_input.get("path"), tool_input.get("content")
            file = repository_path(file, workdir) if isinstance(file, str) else None
            if file is not None and isinstance(content, str):
                previous = contents[file] if file in contents else original(file)
                written[file] = written.get(file, 0) + new_lines(previous, content)
                contents[file] = content
            continue
        for diff in reported_diffs(state):
            file = repository_path(diff["file"], workdir)
            if file is not None:
                written[file] = written.get(file, 0) + diff["additions"]
    return written


def reported_diffs(state):
    """The diff of each file a tool reports in its metadata, as the edit tool does; none if it has another shape."""
    metadata = state.get("metadata")
    inner = metadata.get("metadata") if isinstance(metadata, dict) else None
    files = inner.get("files") if isinstance(inner, dict) else None
    if not isinstance(files, list):
        return []
    return [
        diff
        for diff in files
        if isinstance(diff, dict) and isinstance(diff.get("file"), str) and isinstance(diff.get("additions"), int)
    ]


def new_lines(previous, content):
    """The lines of content that are not in previous, counted as git counts the added lines."""
    matcher = difflib.SequenceMatcher(None, text_lines(previous), text_lines(content), autojunk=False)
    return sum(j2 - j1 for tag, _, _, j1, j2 in matcher.get_opcodes() if tag in ("replace", "insert"))


def text_lines(text):
    return text.replace("\r\n", "\n").removesuffix("\n").split("\n") if text else []


def repository_path(file, workdir):
    """The path as git shows it in the diff, relative to the workdir; None if it is outside it or inside .git."""
    root = Path(workdir).resolve()
    path = Path(file)
    try:
        relative = (path if path.is_absolute() else root / path).resolve().relative_to(root)
    except ValueError:
        return None
    if not relative.parts or relative.parts[0] == ".git":
        return None
    return relative.as_posix()


def read_questions(text):
    """The items of the last "## Questions" section of the answer, outside code blocks.

    The section ends at the next heading or bold label, or at a paragraph after its items. The prompts ask for one
    item per question, so the nested items belong to the question above them.
    """
    lines = outside_code_blocks(text.splitlines())
    starts = [index for index, line in enumerate(lines) if QUESTIONS_HEADING.match(line) or QUESTIONS_LABEL.match(line)]
    if not starts:
        return []
    questions, level = [], None
    for line in lines[starts[-1] + 1 :]:
        if HEADING.match(line) or BOLD_LABEL.match(line):
            break
        item = LIST_ITEM.match(line)
        if item is None:
            if questions and line.strip() and not line[0].isspace():
                break
            continue
        indent = len(item.group(1).expandtabs())
        level = indent if level is None else level
        if indent == level:
            questions.append(item.group(2).strip())
    return [question for question in questions if not NO_QUESTIONS.match(question)]


def outside_code_blocks(lines):
    """The lines with the ones inside code blocks left empty, so their headings and lists do not count."""
    kept, fenced = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
            kept.append("")
        else:
            kept.append("" if fenced else line)
    return kept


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
