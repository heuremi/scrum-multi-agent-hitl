import threading
from copy import deepcopy

from agent_flow.application.ports import BacklogRepository
from agent_flow.domain.backlog import BacklogNotFound


class MemoryBacklogRepository(BacklogRepository):
    """Keeps the backlogs in a dictionary; they are lost when the program closes."""

    def __init__(self):
        self._backlogs = {}
        self._lock = threading.Lock()

    def get(self, backlog_id):
        with self._lock:
            if backlog_id not in self._backlogs:
                raise BacklogNotFound(backlog_id)
            return deepcopy(self._backlogs[backlog_id])

    def save(self, backlog):
        with self._lock:
            self._backlogs[backlog.id] = deepcopy(backlog)
