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
