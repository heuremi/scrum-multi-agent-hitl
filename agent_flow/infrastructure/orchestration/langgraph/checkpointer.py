import logging
from contextlib import contextmanager, nullcontext

import psycopg
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolClosed, PoolTimeout, TooManyRequests

logger = logging.getLogger(__name__)

# What PostgresSaver asks of its connections.
CONNECTION_OPTIONS = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}

# The pool gave no connection: trying again would only wait again.
NO_CONNECTION = (PoolClosed, PoolTimeout, TooManyRequests)


def once_more_if_cut(operation, *args):
    """Run the operation; if its connection is cut, run it once more on a new one from the pool."""
    try:
        return operation(*args)
    except NO_CONNECTION:
        raise
    except psycopg.OperationalError:
        logger.warning("The connection to the checkpoints was cut: trying once more", exc_info=True)
        return operation(*args)


class RetryingPostgresSaver(PostgresSaver):
    """A PostgresSaver that survives one cut connection in a read or a save.

    Saving twice is safe: every save of PostgresSaver writes the same rows again.
    """

    def get_tuple(self, config):
        return once_more_if_cut(super().get_tuple, config)

    def put(self, config, checkpoint, metadata, new_versions):
        return once_more_if_cut(super().put, config, checkpoint, metadata, new_versions)

    def put_writes(self, config, writes, task_id, task_path=""):
        return once_more_if_cut(super().put_writes, config, writes, task_id, task_path)


@contextmanager
def open_postgres_checkpointer(uri):
    """Open the Postgres checkpointer that stores every session (thread_id)."""
    # A direct connection first: if the database is down, it fails right away and says why (the pool would keep trying).
    with PostgresSaver.from_conn_string(uri) as checkpointer:
        checkpointer.setup()
    # The server may close an idle connection: the pool checks it before each use and replaces it.
    with ConnectionPool(uri, min_size=1, kwargs=CONNECTION_OPTIONS, check=ConnectionPool.check_connection) as pool:
        yield RetryingPostgresSaver(pool)


def open_checkpointer(backend, uri):
    """The checkpointer of the chosen backend: "memory" (lost when the program ends) or "postgres"."""
    if backend == "memory":
        return nullcontext(InMemorySaver())
    if backend == "postgres":
        return open_postgres_checkpointer(uri)
    raise ValueError(f"Unknown checkpoint backend: {backend!r}")
