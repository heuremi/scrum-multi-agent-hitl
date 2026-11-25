import threading
from copy import deepcopy

from agent_flow.application.ports import BacklogRepository


class MemoryBacklogRepository(BacklogRepository):
    """Keeps the backlog in memory; it is lost when the program closes."""

    def __init__(self):
        self._backlog = None
        self._lock = threading.Lock()

    def get(self):
        with self._lock:
            return deepcopy(self._backlog)

    def save(self, backlog):
        with self._lock:
            self._backlog = deepcopy(backlog)
