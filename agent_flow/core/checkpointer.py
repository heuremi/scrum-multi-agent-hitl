from contextlib import contextmanager

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver

from agent_flow.config import CHECKPOINT_BACKEND, POSTGRES_URI


@contextmanager
def open_checkpointer(backend=CHECKPOINT_BACKEND, uri=POSTGRES_URI):
    """Open the checkpointer that stores every session (thread_id)."""
    if backend == "memory":
        yield InMemorySaver()
    elif backend == "postgres":
        with PostgresSaver.from_conn_string(uri) as checkpointer:
            checkpointer.setup()
            yield checkpointer
    else:
        raise ValueError(f"Unknown checkpoint backend: {backend!r}")
