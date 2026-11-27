import threading

from agent_flow.application.ports import DevelopmentHistory
from agent_flow.domain.development import DevelopmentEvent


class MemoryDevelopmentHistory(DevelopmentHistory):
    """Keeps the history of every development until the program closes."""

    def __init__(self):
        self._followed: str | None = None
        self._events: dict[str, list[DevelopmentEvent]] = {}
        self._lock = threading.Lock()

    def follow(self, development_id):
        with self._lock:
            self._followed = development_id

    def add(self, development_id, event):
        with self._lock:
            self._events.setdefault(development_id, []).append(event)

    def add_agent_event(self, event: DevelopmentEvent) -> None:
        """Called by the developer agent while it works, from the thread that runs the step."""
        with self._lock:
            if self._followed is not None:
                self._events.setdefault(self._followed, []).append(event)

    def events(self, development_id, start=0):
        with self._lock:
            return self._events.get(development_id, [])[start:]
