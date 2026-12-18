import psycopg
import pytest
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.errors import UniqueViolation
from psycopg_pool import PoolClosed, PoolTimeout, TooManyRequests

from agent_flow.infrastructure.orchestration.langgraph.checkpointer import RetryingPostgresSaver

CUT = psycopg.OperationalError("consuming input failed: server closed the connection unexpectedly")

CALLS = {
    "get_tuple": ({"configurable": {"thread_id": "t"}},),
    "put": ({"configurable": {"thread_id": "t"}}, {"id": "c"}, {}, {}),
    "put_writes": ({"configurable": {"thread_id": "t"}}, [("answer", "yes")], "task", ""),
}


def cut_first(times, result, error=CUT):
    """A PostgresSaver method that fails with the error the first times it runs."""
    calls = []

    def method(self, *args):
        calls.append(args)
        if len(calls) <= times:
            raise error
        return result

    return method, calls


@pytest.mark.parametrize("name", CALLS)
def test_an_operation_whose_connection_is_cut_once_runs_again(monkeypatch, name):
    method, calls = cut_first(1, "done")
    monkeypatch.setattr(PostgresSaver, name, method)

    result = getattr(RetryingPostgresSaver(object()), name)(*CALLS[name])

    assert result == "done"
    assert calls == [CALLS[name], CALLS[name]]


@pytest.mark.parametrize("name", CALLS)
def test_a_second_cut_reaches_the_graph(monkeypatch, name):
    method, calls = cut_first(2, "done")
    monkeypatch.setattr(PostgresSaver, name, method)

    with pytest.raises(psycopg.OperationalError):
        getattr(RetryingPostgresSaver(object()), name)(*CALLS[name])
    assert len(calls) == 2


@pytest.mark.parametrize(
    "error",
    [
        PoolTimeout("couldn't get a connection after 30.00 sec"),
        PoolClosed("the pool is closed"),
        TooManyRequests("the pool has too many requests waiting"),
        UniqueViolation("duplicate key"),
        ValueError("not a database error"),
    ],
)
def test_an_error_that_is_not_a_cut_connection_is_not_tried_again(monkeypatch, error):
    method, calls = cut_first(1, "done", error)
    monkeypatch.setattr(PostgresSaver, "put", method)

    with pytest.raises(type(error)):
        RetryingPostgresSaver(object()).put(*CALLS["put"])
    assert len(calls) == 1


def test_an_operation_that_works_runs_once(monkeypatch):
    method, calls = cut_first(0, "done")
    monkeypatch.setattr(PostgresSaver, "put", method)

    assert RetryingPostgresSaver(object()).put(*CALLS["put"]) == "done"
    assert len(calls) == 1
