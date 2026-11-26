import threading

from agent_flow.application.ports import AgentEventLog
from agent_flow.domain.agent_run import AgentEvent

MAX_EVENTS = 2000
LIMIT_REACHED = AgentEvent("error", "Too many events", "The next events of this development are not shown.")


class MemoryAgentEventLog(AgentEventLog):
    """Keeps the events of the last development only; they are lost when the program closes."""

    def __init__(self, max_events=MAX_EVENTS):
        self.max_events = max_events
        self._development_id: str | None = None
        self._events: list[AgentEvent] = []
        self._lock = threading.Lock()

    def follow(self, development_id):
        with self._lock:
            if development_id != self._development_id:
                self._development_id = development_id
                self._events = []

    def add(self, event: AgentEvent) -> None:
        """Called by the agent while it works, from the thread that runs the step."""
        with self._lock:
            if self._development_id is None or len(self._events) > self.max_events:
                return
            self._events.append(event if len(self._events) < self.max_events else LIMIT_REACHED)

    def events(self, development_id, start=0):
        with self._lock:
            if development_id != self._development_id:
                return []
            return self._events[start:]
