import sys

from agent_flow.config import WORKDIR
from agent_flow.core.session.langgraph import LangGraphSessionService
from agent_flow.interfaces.cli import run
from agent_flow.shared.git import is_empty_dir, is_git_root


def main():
    if not WORKDIR:
        sys.exit("WORKDIR is not set in .env.")
    if not is_empty_dir(WORKDIR) and not is_git_root(WORKDIR):
        sys.exit(f"WORKDIR ({WORKDIR}) must be an empty folder or a clone of the project's repository.")

    # composition root: choose the SessionService implementation here
    run(LangGraphSessionService())


if __name__ == "__main__":
    main()
