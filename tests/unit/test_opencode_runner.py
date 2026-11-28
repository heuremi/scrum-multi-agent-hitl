import io
import json
import threading

from agent_flow.infrastructure.agents.developer.opencode import runner
from agent_flow.infrastructure.agents.developer.opencode.runner import OpenCodeRunner


def line(event):
    return json.dumps(event) + "\n"


TEXT = {"type": "text", "sessionID": "ses-1", "part": {"text": "Done."}}
STEP_FINISH = {"type": "step_finish", "part": {"tokens": {"input": 10, "output": 5}}}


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
