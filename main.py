import sys

import psycopg

from agent_flow.config import CHECKPOINT_BACKEND, POSTGRES_URI, WORKDIR
from agent_flow.core.checkpointer import open_checkpointer
from agent_flow.core.graph import build_graph
from agent_flow.core.session.langgraph import LangGraphSessionService
from agent_flow.interfaces.cli import run
from agent_flow.shared.git import is_empty_dir, is_git_root


def main():
    if not WORKDIR:
        sys.exit("WORKDIR is not set in .env.")
    if not is_empty_dir(WORKDIR) and not is_git_root(WORKDIR):
        sys.exit(f"WORKDIR ({WORKDIR}) must be an empty folder or a clone of the project's repository.")
    if CHECKPOINT_BACKEND == "postgres" and not POSTGRES_URI:
        sys.exit("POSTGRES_URI is not set in .env.")

    # composition root: choose the SessionService implementation and the checkpointer here
    try:
        with open_checkpointer() as checkpointer:
            run(LangGraphSessionService(build_graph(checkpointer)))
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to Postgres: {error}Is the database running (docker compose up -d)?")



if __name__ == "__main__":
    main()
