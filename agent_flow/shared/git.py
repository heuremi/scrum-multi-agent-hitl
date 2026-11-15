import os
import subprocess
from pathlib import Path


def run_git(args, path):
    """Return the output of a git command, or None if it fails."""
    try:
        result = subprocess.run(["git", *args], cwd=path, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.rstrip()


def is_git_root(path):
    top = run_git(["rev-parse", "--show-toplevel"], path)
    return top is not None and Path(top).resolve() == Path(path).resolve()


def is_empty_dir(path):
    """True when path does not exist yet or is a folder with nothing inside."""
    return not os.path.exists(path) or (os.path.isdir(path) and not os.listdir(path))


def clone(url, path):
    """Clone url into the empty folder path. Return (success, git's message)."""
    os.makedirs(path, exist_ok=True)
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run(
            ["git", "clone", "--", url, "."], cwd=path, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
    except OSError as error:
        return False, str(error)
    return result.returncode == 0, (result.stderr or result.stdout).strip()


def current_branch(path):
    return run_git(["branch", "--show-current"], path) or ""


def uncommitted_changes(path):
    """Return the modified, deleted and untracked files, one per line ("" if none)."""
    return run_git(["status", "--porcelain"], path) or ""
