import os
import subprocess
from pathlib import Path
from agent_flow.shared.process import kill_process_tree

CLONE_TIMEOUT = 300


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


def clone(url, path, timeout=CLONE_TIMEOUT):
    """Clone url into the empty folder path. Return (success, git's message)."""
    os.makedirs(path, exist_ok=True)
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        process = subprocess.Popen(
            ["git", "clone", "--", url, "."],
            cwd=path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as error:
        return False, str(error)

    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_process_tree(process)
        process.communicate()
        return False, f"git clone did not finish within {timeout} seconds. Empty {path} before trying again."
    return process.returncode == 0, (stderr or stdout).strip()


def current_branch(path):
    return run_git(["branch", "--show-current"], path) or ""


def uncommitted_changes(path):
    """Return the modified, deleted and untracked files, one per line ("" if none)."""
    return run_git(["status", "--porcelain"], path) or ""
