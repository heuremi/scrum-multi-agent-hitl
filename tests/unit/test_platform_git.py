import shutil
import subprocess

import pytest

from agent_flow.infrastructure.platform.git import added_lines, default_branch, file_at, ignored, snapshot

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


def test_the_content_of_a_file_in_a_snapshot(tmp_path):
    repository = git_repository(tmp_path)
    (repository / "calc.cpp").write_text("int a;\n", encoding="utf-8")
    tree = snapshot(repository)

    assert file_at(tree, "calc.cpp", repository) == "int a;\n"
    assert file_at(tree, "missing.cpp", repository) == ""


def test_the_ignored_files(tmp_path):
    repository = git_repository(tmp_path)
    (repository / ".gitignore").write_text(".env\n", encoding="utf-8")

    assert ignored([".env", "calc.cpp"], repository) == {".env"}
    assert ignored(["calc.cpp"], repository) == set()


def test_no_snapshot_of_a_folder_that_is_not_the_root_of_a_repository(tmp_path):
    repository = git_repository(tmp_path)
    (repository / "src").mkdir()

    assert snapshot(repository / "src") is None


def test_the_default_branch_of_the_remote(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "trunk"], cwd=source, check=True)
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, "commit", "-q", "--allow-empty", "-m", "init"], cwd=source, check=True)
    subprocess.run(["git", "clone", "-q", str(source), "clone"], cwd=tmp_path, check=True)

    assert default_branch(tmp_path / "clone") == "trunk"


def test_no_default_branch_without_a_remote(tmp_path):
    assert default_branch(git_repository(tmp_path)) is None
