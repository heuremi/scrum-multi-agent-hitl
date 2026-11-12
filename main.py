import sys

from agent_flow.config import WORKDIR
from agent_flow.core.session.langgraph import LangGraphSessionService
from agent_flow.interfaces.cli import run


def main():
    if not WORKDIR:
        sys.exit("WORKDIR is not set in .env.")

    # composition root: choose the SessionService implementation here
    run(LangGraphSessionService())


if __name__ == "__main__":
    main()
