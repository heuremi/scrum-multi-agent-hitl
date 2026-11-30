import shutil
import subprocess

import pytest

from agent_flow.infrastructure.platform.git import added_lines, snapshot

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def git_repository(path):
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    return path


def test_the_lines_added_between_two_snapshots(tmp_path):
    repository = git_repository(tmp_path)
    (repository / "calc.cpp").write_text("int a;\n", encoding="utf-8")
    before = snapshot(repository)

    (repository / "calc.cpp").write_text("int a;\nint b;\n", encoding="utf-8")
    (repository / "new file.txt").write_text("one\ntwo\n", encoding="utf-8")
    after = snapshot(repository)

    assert added_lines(before, after, repository) == {"calc.cpp": 1, "new file.txt": 2}


def test_a_snapshot_does_not_touch_the_index(tmp_path):
    repository = git_repository(tmp_path)
    (repository / "calc.cpp").write_text("int a;\n", encoding="utf-8")

    snapshot(repository)

    status = subprocess.run(["git", "status", "--porcelain"], cwd=repository, capture_output=True, text=True).stdout
    assert status == "?? calc.cpp\n"


def test_no_snapshot_of_a_folder_that_is_not_the_root_of_a_repository(tmp_path):
    repository = git_repository(tmp_path)
    (repository / "src").mkdir()

    assert snapshot(repository / "src") is None
