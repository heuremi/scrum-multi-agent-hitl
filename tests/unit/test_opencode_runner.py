import io
import json
import shutil
import subprocess
import threading

import pytest

from agent_flow.infrastructure.agents.developer.opencode import runner
from agent_flow.infrastructure.agents.developer.opencode.ask_human import ASK_HUMAN_TOOL, QUESTIONS_SENT, too_many
from agent_flow.infrastructure.agents.developer.opencode.runner import OpenCodeRunner, read_questions
from agent_flow.infrastructure.platform.git import snapshot


def line(event):
    return json.dumps(event) + "\n"


TEXT = {"type": "text", "sessionID": "ses-1", "part": {"text": "Done."}}
STEP_FINISH = {"type": "step_finish", "part": {"tokens": {"input": 10, "output": 5}}}
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
ASK = {
    "type": "tool_use",
    "sessionID": "ses-1",
    "part": {
        "tool": ASK_HUMAN_TOOL,
        "state": {"status": "completed", "input": {"questions": [LANGUAGE]}, "output": QUESTIONS_SENT},
    },
}


class BlockedOutput:
    """Gives its lines, then waits until the process is killed, like OpenCode stuck in a command."""

    def __init__(self, lines):
        self.lines = lines
        self.killed = threading.Event()

    def __iter__(self):
        yield from self.lines
        self.killed.wait(timeout=5)


class FakeProcess:
    """Writes the scripted lines on stdout; the last one created is in FakeProcess.last."""

    lines = []
    blocked = False
    returncode = 0
    pid = 1

    def __init__(self, command, **options):
        self.options = options
        self.stdin = io.StringIO()
        self.stdout = BlockedOutput(self.lines) if FakeProcess.blocked else iter(self.lines)
        self.stderr = io.StringIO("")
        FakeProcess.last = self

    def wait(self):
        return self.returncode


def fake_opencode(monkeypatch, lines, blocked=False):
    monkeypatch.setattr(runner.shutil, "which", lambda name: "opencode")
    monkeypatch.setattr(runner.subprocess, "Popen", FakeProcess)
    monkeypatch.setattr(FakeProcess, "lines", lines)
    monkeypatch.setattr(FakeProcess, "blocked", blocked)
    monkeypatch.setattr(runner, "kill_process_tree", lambda process: process.stdout.killed.set())


def test_opencode_works_in_the_workdir_even_if_the_shell_is_elsewhere(monkeypatch, tmp_path):
    monkeypatch.setenv("PWD", "/c/Users/someone/another-folder")
    fake_opencode(monkeypatch, [])

    OpenCodeRunner("model", str(tmp_path)).run("build", "Hello", timeout=1)

    assert FakeProcess.last.options["cwd"] == str(tmp_path)
    assert "PWD" not in FakeProcess.last.options["env"]


def test_each_event_is_published_while_opencode_works_and_the_result_is_the_same(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, [line(TEXT), "not json\n", line(STEP_FINISH)])
    published = []

    result = OpenCodeRunner("model", str(tmp_path), on_event=published.append).run("build", "Hello", timeout=1)

    assert published == [TEXT, STEP_FINISH]
    assert result.success and result.output == "Done." and result.session == "ses-1"
    assert result.usage["input_tokens"] == 10
    assert FakeProcess.last.stdin.closed


def test_a_failing_listener_does_not_stop_the_run(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, [line(TEXT)])

    def fail(event):
        raise RuntimeError("the listener broke")

    result = OpenCodeRunner("model", str(tmp_path), on_event=fail).run("build", "Hello", timeout=1)

    assert result.success and result.output == "Done."


def test_opencode_is_killed_after_the_timeout_and_keeps_the_events_until_then(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, [line(TEXT)], blocked=True)
    published = []

    result = OpenCodeRunner("model", str(tmp_path), on_event=published.append).run("build", "Hello", timeout=0.1)

    assert not result.success
    assert result.output == "OpenCode did not finish within 0.1 seconds."
    assert result.session == "ses-1"
    assert published == [TEXT]


def test_opencode_is_cut_after_the_step_that_asked_and_the_questions_wait(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, [line(ASK), line(STEP_FINISH)], blocked=True)
    monkeypatch.setattr(FakeProcess, "returncode", 1)  # what taskkill leaves
    result = OpenCodeRunner("model", str(tmp_path)).run("plan", "Hello", timeout=5, questions_left=4)
    assert result.success and result.pending_questions == [LANGUAGE]
    assert result.usage["input_tokens"] == 10
    assert FakeProcess.last.stdout.killed.is_set()


def test_a_refused_or_failed_ask_is_not_a_question_and_opencode_goes_on(monkeypatch, tmp_path):
    refused = {**ASK, "part": {**ASK["part"], "state": {**ASK["part"]["state"], "output": too_many(1)}}}
    failed = {**ASK, "part": {**ASK["part"], "state": {"status": "error", "error": "header too long"}}}
    fake_opencode(monkeypatch, [line(refused), line(failed), line(STEP_FINISH), line(TEXT)])
    result = OpenCodeRunner("model", str(tmp_path)).run("plan", "Hello", timeout=5, questions_left=1)
    assert result.success and result.pending_questions == [] and result.output == "Done."


def test_a_timeout_after_asking_is_a_failure_without_questions(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, [line(ASK)], blocked=True)
    result = OpenCodeRunner("model", str(tmp_path)).run("plan", "Hello", timeout=0.1, questions_left=4)
    assert not result.success and result.pending_questions == []


def test_an_error_exit_after_asking_is_a_failure_without_questions(monkeypatch, tmp_path):
    error = {"type": "error", "sessionID": "ses-1", "error": {"name": "APIError", "message": "Rate limit"}}
    fake_opencode(monkeypatch, [line(ASK), line(error)])
    monkeypatch.setattr(FakeProcess, "returncode", 1)
    result = OpenCodeRunner("model", str(tmp_path)).run("plan", "Hello", timeout=5, questions_left=4)
    assert not result.success and result.pending_questions == [] and result.output == "Rate limit"


def test_opencode_gets_the_questions_left(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, [line(TEXT)])
    OpenCodeRunner("model", str(tmp_path)).run("plan", "Hello", timeout=5, questions_left=3)
    assert FakeProcess.last.options["env"]["AGENT_FLOW_QUESTIONS_LEFT"] == "3"


def test_the_tokens_of_every_step_are_added_up():
    steps = [
        {"input": 100, "output": 30, "reasoning": 20, "cache": {"read": 50, "write": 10}},
        {"input": 40, "output": 5},
    ]

    usage = None
    for tokens in steps:
        usage = runner.add_tokens(usage, tokens)

    assert usage == {
        "input_tokens": 140,
        "output_tokens": 35,
        "reasoning_tokens": 20,
        "cache_read_tokens": 50,
        "cache_write_tokens": 10,
    }


def test_an_answer_without_questions_has_none():
    assert read_questions("## Plan\n- Add the endpoint.") == []


def test_the_items_of_the_questions_section_are_the_questions():
    text = "## Plan\n- Add the endpoint.\n\n## Questions\n- Which database?\n1. Is login required?\n"

    assert read_questions(text) == ["Which database?", "Is login required?"]


def test_the_questions_section_ends_at_the_next_heading():
    text = "## Questions\n- Which database?\n\n## Definition of Done\n- [x] Tests: they pass"

    assert read_questions(text) == ["Which database?"]


def test_nested_items_belong_to_their_question():
    text = "**Questions:**\n- Which database?\n  - Postgres\n  - SQLite\n- Is login required?"

    assert read_questions(text) == ["Which database?", "Is login required?"]


def test_only_the_last_questions_section_counts():
    text = "### Questions\n- An old doubt?\n\n## Answers\nApplied.\n\n## Preguntas\n- ¿Qué base de datos?"

    assert read_questions(text) == ["¿Qué base de datos?"]


def test_saying_there_are_no_questions_is_not_a_question():
    assert read_questions("## Questions\n- None at this time.") == []


def test_numbered_or_longer_questions_headings_count():
    assert read_questions("## 6. Questions\n- Which database?") == ["Which database?"]
    assert read_questions("## Open questions\n- Which database?") == ["Which database?"]


def test_the_questions_section_ends_at_a_bold_label_or_a_paragraph():
    bold = "**Questions:**\n- Which database?\n\n**Assumptions:**\n- I assume Postgres."
    paragraph = "## Questions\n- Which database?\n\nThe files that change:\n- a.py"

    assert read_questions(bold) == ["Which database?"]
    assert read_questions(paragraph) == ["Which database?"]


def test_a_questions_heading_inside_a_code_block_does_not_count():
    text = "## Questions\n- Which database?\n\n```markdown\n## Questions\n- An example?\n```"

    assert read_questions(text) == ["Which database?"]


def edit_event(file, additions, status="completed"):
    diff = {"file": file, "additions": additions, "deletions": 0}
    state = {"status": status, "input": {"path": file}, "metadata": {"metadata": {"files": [diff]}}}
    return {"type": "tool_use", "part": {"tool": "edit", "state": state}}


def write_event(path, content):
    state = {"status": "completed", "input": {"path": path, "content": content}, "metadata": {"metadata": {}}}
    return {"type": "tool_use", "part": {"tool": "write", "state": state}}


def nothing_before(file):
    return ""


def test_the_written_lines_come_from_the_edit_and_write_tools(tmp_path):
    stdout = line(write_event("a.txt", "one\ntwo\nthree\n")) + line(edit_event("a.txt", 1)) + line(edit_event("b.txt", 5, "error"))

    assert runner.read_edits(stdout, tmp_path, nothing_before) == {"a.txt": 4}


def test_a_write_over_a_file_counts_only_the_lines_it_changed(tmp_path):
    first = "".join(f"line {number}\n" for number in range(100))
    second = first.replace("line 50\n", "line fifty\n")
    stdout = line(write_event("big.txt", second)) + line(write_event("big.txt", second + "line 100\n"))

    assert runner.read_edits(stdout, tmp_path, lambda file: first) == {"big.txt": 2}


def test_unexpected_tool_metadata_is_left_out(tmp_path):
    shapes = [{"metadata": {"files": ["a.txt"]}}, {"metadata": {"files": {"a.txt": 1}}}, {"metadata": "text"}, ["a"]]
    stdout = "".join(
        line({"type": "tool_use", "part": {"tool": "jira_getIssue", "state": {"status": "completed", "metadata": shape}}})
        for shape in shapes
    )

    assert runner.read_edits(stdout, tmp_path, nothing_before) == {}


def test_measuring_never_stops_the_run(monkeypatch, tmp_path):
    def broken(*args):
        raise PermissionError("the temporary index is in use")

    monkeypatch.setattr(runner, "snapshot", broken)

    assert runner.snapshot_before(tmp_path) is None
    assert runner.code_changes(tmp_path, "tree", "") is None


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_the_reworked_lines_are_the_written_ones_missing_from_the_diff_of_their_file(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")
    before = snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("one\nTWO\nthree\n", encoding="utf-8")
    (tmp_path / "package-lock.json").write_text("{}\n" * 50, encoding="utf-8")
    (tmp_path / ".env").write_text("KEY=1\n", encoding="utf-8")
    stdout = (
        line(write_event("a.txt", "one\ntwo\nthree\n"))
        + line(edit_event(str(tmp_path / "a.txt"), 1))
        + line(write_event(".env", "KEY=1\n"))
        + line(write_event(str(tmp_path.parent / "try_it.py"), "print('a')\n" * 10))
    )

    changes = runner.code_changes(str(tmp_path), before, stdout)

    assert changes == {"written_lines": 4, "reworked_lines": 1, "files_changed_by_commands": 1}


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_a_file_a_command_changed_after_the_tools_is_flagged(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "a.cpp").write_text("int x=1;\nint y=2;\nint z=3;\n", encoding="utf-8")
    before = snapshot(tmp_path)
    formatted = "int x = 1;\nint y = 2;\nint z = 3;\nint w = 4;\nint v = 5;\n"
    (tmp_path / "a.cpp").write_text(formatted, encoding="utf-8")

    changes = runner.code_changes(str(tmp_path), before, line(edit_event("a.cpp", 3)))

    assert changes == {"written_lines": 3, "reworked_lines": 0, "files_changed_by_commands": 1}


def test_the_files_outside_the_workdir_are_not_measured(tmp_path):
    workdir = tmp_path / "repository"
    stdout = (
        line(write_event(str(tmp_path / "try_it.py"), "print('a')\n"))
        + line(write_event("../try_it_too.py", "print('b')\n"))
        + line(edit_event(".git/config", 3))
        + line(edit_event("src/../calc.cpp", 2))
    )

    assert runner.read_edits(stdout, workdir, nothing_before) == {"calc.cpp": 2}
