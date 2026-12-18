import os
import subprocess

from agent_flow.application.ports import Workdir
from agent_flow.infrastructure.platform.git import current_branch, is_git_root, run_git
from agent_flow.infrastructure.platform.process import kill_process_tree

CLONE_TIMEOUT = 300


class GitWorkdir(Workdir):
    def __init__(self, path, clone_timeout=CLONE_TIMEOUT):
        self.path = path
        self.clone_timeout = clone_timeout

    def is_empty(self):
        """True when the folder does not exist yet or has nothing inside."""
        return not os.path.exists(self.path) or (os.path.isdir(self.path) and not os.listdir(self.path))

    def is_repository_root(self):
        return is_git_root(self.path)

    def current_branch(self):
        return current_branch(self.path)

    def uncommitted_changes(self):
        """Return the modified, deleted and untracked files, one per line ("" if none)."""
        return run_git(["status", "--porcelain"], self.path) or ""

    def head_commit(self):
        return run_git(["rev-parse", "--verify", "--quiet", "HEAD"], self.path) or ""

    def remote_url(self):
        return run_git(["remote", "get-url", "origin"], self.path) or ""

    def clone(self, url):
        """Clone url into the empty folder. Return (success, git's message)."""
        os.makedirs(self.path, exist_ok=True)
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        try:
            process = subprocess.Popen(
                ["git", "clone", "--", url, "."],
                cwd=self.path,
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
            stdout, stderr = process.communicate(timeout=self.clone_timeout)
        except subprocess.TimeoutExpired:
            kill_process_tree(process)
            process.communicate()
            return False, f"git clone did not finish within {self.clone_timeout} seconds. Empty {self.path} before trying again."
        return process.returncode == 0, (stderr or stdout).strip()
