from agent_flow.application.ports import ConnectionNotConfigured
from agent_flow.application.use_cases.connections import Connections
from agent_flow.domain.connection import ConnectionState, ConnectionStatus
from tests.fakes import FakeConnection


def test_a_connection_that_passes_its_check_is_connected():
    connections = Connections([FakeConnection("tracker", "Tracker")])

    assert connections.status() == [ConnectionStatus("tracker", "Tracker", ConnectionState.CONNECTED, "")]


def test_a_connection_without_its_settings_is_not_configured_and_says_why():
    connections = Connections([FakeConnection("tracker", "Tracker", ConnectionNotConfigured("TOKEN is not set."))])

    assert connections.status() == [
        ConnectionStatus("tracker", "Tracker", ConnectionState.NOT_CONFIGURED, "TOKEN is not set.")
    ]


def test_any_other_error_of_the_check_is_a_failed_connection_with_the_error_as_reason():
    connections = Connections([FakeConnection("tracker", "Tracker", RuntimeError("boom"))])

    assert connections.status() == [ConnectionStatus("tracker", "Tracker", ConnectionState.FAILED, "boom")]


def test_a_failed_check_whose_error_has_no_words_gives_its_type_as_reason():
    connections = Connections([FakeConnection("tracker", "Tracker", TimeoutError())])

    assert connections.status() == [ConnectionStatus("tracker", "Tracker", ConnectionState.FAILED, "TimeoutError")]


def test_the_statuses_come_in_the_order_of_the_connections():
    connections = Connections(
        [FakeConnection("first", "First", RuntimeError("down")), FakeConnection("second", "Second")]
    )

    assert [status.id for status in connections.status()] == ["first", "second"]
