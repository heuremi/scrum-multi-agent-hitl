import os
import subprocess
import tempfile
from pathlib import Path


def run_git(args, path, env=None):
    """Return the output of a git command, or None if it fails."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=path,
            env={**os.environ, **env} if env else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.rstrip()


def is_git_root(path):
    top = run_git(["rev-parse", "--show-toplevel"], path)
    return top is not None and Path(top).resolve() == Path(path).resolve()


def snapshot(path):
    """The tree of every file of the repository, also the untracked ones, without touching the index.

    None if the folder is not the root of a repository, so it never reads a bigger repository that contains it.
    """
    if not is_git_root(path):
        return None
    with tempfile.TemporaryDirectory() as folder:
        env = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
        if run_git(["add", "--all"], path, env) is None:
            return None
        return run_git(["write-tree"], path, env)


def added_lines(before, after, path):
    """The lines added to each file between two trees, by path; binary files add none. None if git fails."""
    output = run_git(["diff", "--numstat", "--no-renames", "-z", before, after], path)
    if output is None:
        return None
    added = {}
    for entry in filter(None, output.split("\0")):
        additions, _, file = entry.split("\t", 2)
        added[file] = int(additions) if additions.isdigit() else 0
    return added
