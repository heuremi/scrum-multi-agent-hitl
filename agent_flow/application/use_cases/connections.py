from concurrent.futures import ThreadPoolExecutor

from agent_flow.application.ports import Connection, ConnectionNotConfigured
from agent_flow.domain.connection import ConnectionState, ConnectionStatus


class Connections:
    """The outside services the agents use, checked on request."""

    def __init__(self, connections: list[Connection]):
        self.connections = list(connections)

    def status(self) -> list[ConnectionStatus]:
        """Checks every connection now, at the same time, and answers in their order."""
        if not self.connections:
            return []
        with ThreadPoolExecutor(max_workers=len(self.connections)) as pool:
            return list(pool.map(status_of, self.connections))


def status_of(connection: Connection) -> ConnectionStatus:
    try:
        connection.check()
    except ConnectionNotConfigured as error:
        return ConnectionStatus(connection.id, connection.name, ConnectionState.NOT_CONFIGURED, str(error))
    except Exception as error:
        reason = str(error) or type(error).__name__  # some errors carry no words
        return ConnectionStatus(connection.id, connection.name, ConnectionState.FAILED, reason)
    return ConnectionStatus(connection.id, connection.name, ConnectionState.CONNECTED)
