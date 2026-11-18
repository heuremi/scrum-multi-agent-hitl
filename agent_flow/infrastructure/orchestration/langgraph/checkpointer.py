from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver


@contextmanager
def open_postgres_checkpointer(uri):
    """Open the Postgres checkpointer that stores every session (thread_id)."""
    with PostgresSaver.from_conn_string(uri) as checkpointer:
        checkpointer.setup()
        yield checkpointer
