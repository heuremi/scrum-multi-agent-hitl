import os
import uuid
from typing import TypedDict

import psycopg
import pytest
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

from agent_flow.infrastructure.orchestration.langgraph.checkpointer import open_checkpointer

POSTGRES_URI = os.getenv("TEST_POSTGRES_URI")

needs_postgres = pytest.mark.skipif(not POSTGRES_URI, reason="needs a real Postgres: set TEST_POSTGRES_URI")


class State(TypedDict):
    answer: str


def ask(state: State):
    return {"answer": interrupt("Go on?")}


def waiting_graph(checkpointer):
    """A graph that stops to wait for a human, as the real ones do."""
    builder = StateGraph(State)
    builder.add_node("ask", ask)
    builder.add_edge(START, "ask")
    builder.add_edge("ask", END)
    return builder.compile(checkpointer=checkpointer)


def close_connections(application):
    """Close from the server the connections of an application, as a database that goes idle does. Return how many."""
    with psycopg.connect(POSTGRES_URI, autocommit=True) as connection:
        closed = connection.execute(
            "SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity WHERE application_name = %s",
            (application,),
        ).fetchall()
    return len(closed)


@needs_postgres
def test_a_run_goes_on_after_the_server_closes_the_connection():
    application = f"checkpointer-test-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": application}}
    with open_checkpointer("postgres", make_conninfo(POSTGRES_URI, application_name=application)) as checkpointer:
        graph = waiting_graph(checkpointer)
        graph.invoke({"answer": ""}, config)

        assert close_connections(application) == 1
        result = graph.invoke(Command(resume="yes"), config)

        checkpointer.delete_thread(application)
    assert result["answer"] == "yes"


@needs_postgres
def test_a_run_goes_on_when_the_connection_is_cut_after_the_pool_checked_it(monkeypatch):
    monkeypatch.setattr(ConnectionPool, "check_connection", staticmethod(lambda connection: None))
    application = f"checkpointer-test-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": application}}
    with open_checkpointer("postgres", make_conninfo(POSTGRES_URI, application_name=application)) as checkpointer:
        graph = waiting_graph(checkpointer)
        graph.invoke({"answer": ""}, config)

        assert close_connections(application) == 1
        result = graph.invoke(Command(resume="yes"), config)

        checkpointer.delete_thread(application)
    assert result["answer"] == "yes"


def test_opening_says_why_right_away_when_the_database_is_down():
    nothing_listens = "postgresql://agent_flow:agent_flow@127.0.0.1:1/agent_flow?connect_timeout=2"
    with pytest.raises(psycopg.OperationalError, match="connection (failed|timeout expired)"):
        with open_checkpointer("postgres", nothing_listens):
            pass
