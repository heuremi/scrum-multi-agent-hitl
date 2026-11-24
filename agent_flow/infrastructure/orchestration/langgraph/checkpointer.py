from contextlib import contextmanager, nullcontext

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver


@contextmanager
def open_postgres_checkpointer(uri):
    """Open the Postgres checkpointer that stores every session (thread_id)."""
    with PostgresSaver.from_conn_string(uri) as checkpointer:
        checkpointer.setup()
        yield checkpointer


def open_checkpointer(backend, uri):
    """The checkpointer of the chosen backend: "memory" (lost when the program ends) or "postgres"."""
    if backend == "memory":
        return nullcontext(InMemorySaver())
    if backend == "postgres":
        return open_postgres_checkpointer(uri)
    raise ValueError(f"Unknown checkpoint backend: {backend!r}")
