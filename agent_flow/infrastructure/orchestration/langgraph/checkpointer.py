from contextlib import contextmanager, nullcontext

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# What PostgresSaver asks of its connections.
CONNECTION_OPTIONS = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}


@contextmanager
def open_postgres_checkpointer(uri):
    """Open the Postgres checkpointer that stores every session (thread_id)."""
    # A direct connection first: if the database is down, it fails right away and says why (the pool would keep trying).
    with PostgresSaver.from_conn_string(uri) as checkpointer:
        checkpointer.setup()
    # The server may close an idle connection: the pool checks it before each use and replaces it.
    with ConnectionPool(uri, min_size=1, kwargs=CONNECTION_OPTIONS, check=ConnectionPool.check_connection) as pool:
        yield PostgresSaver(pool)


def open_checkpointer(backend, uri):
    """The checkpointer of the chosen backend: "memory" (lost when the program ends) or "postgres"."""
    if backend == "memory":
        return nullcontext(InMemorySaver())
    if backend == "postgres":
        return open_postgres_checkpointer(uri)
    raise ValueError(f"Unknown checkpoint backend: {backend!r}")
