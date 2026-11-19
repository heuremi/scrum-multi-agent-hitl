from agent_flow.infrastructure.agents.developer.opencode import runner
from agent_flow.infrastructure.agents.developer.opencode.runner import OpenCodeRunner


class FakeProcess:
    returncode = 0

    def __init__(self, command, **options):
        FakeProcess.options = options

    def communicate(self, message, timeout=None):
        return "", ""


def test_opencode_works_in_the_workdir_even_if_the_shell_is_elsewhere(monkeypatch, tmp_path):
    monkeypatch.setenv("PWD", "/c/Users/someone/another-folder")
    monkeypatch.setattr(runner.shutil, "which", lambda name: "opencode")
    monkeypatch.setattr(runner.subprocess, "Popen", FakeProcess)

    OpenCodeRunner("model", str(tmp_path)).run("build", "Hello", timeout=1)

    assert FakeProcess.options["cwd"] == str(tmp_path)
    assert "PWD" not in FakeProcess.options["env"]
