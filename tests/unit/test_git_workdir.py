import shutil
import subprocess

import pytest

from agent_flow.infrastructure.workdir.git import GitWorkdir

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def git(path, *args):
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    return subprocess.run(["git", *identity, *args], cwd=path, check=True, capture_output=True, text=True).stdout.strip()


def test_head_commit_is_the_sha_of_head(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "first")

    assert GitWorkdir(str(tmp_path)).head_commit() == git(tmp_path, "rev-parse", "HEAD")


def test_without_commits_head_is_empty(tmp_path):
    git(tmp_path, "init", "-q")

    assert GitWorkdir(str(tmp_path)).head_commit() == ""


def test_remote_url_is_origins(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "remote", "add", "origin", "https://github.com/acme/app.git")

    assert GitWorkdir(str(tmp_path)).remote_url() == "https://github.com/acme/app.git"


def test_without_origin_the_remote_is_empty(tmp_path):
    git(tmp_path, "init", "-q")

    assert GitWorkdir(str(tmp_path)).remote_url() == ""
