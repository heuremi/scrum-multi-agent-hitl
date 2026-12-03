import threading
from copy import copy

from agent_flow.application.ports import TaskRepository
from agent_flow.domain.development import Development, MachineBusy
from agent_flow.domain.task import Task, TaskInProgress


class MemoryTaskRepository(TaskRepository):
    """Keeps the developments in a dictionary; they are lost when the program closes."""

    def __init__(self):
        self._developments: dict[str, Development] = {}  # by id, in creation order
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            return self._task(key)

    def save(self, task):
        with self._lock:
            for development in task.developments:
                self._check_unique(development)
            for development in task.developments:
                self._developments[development.id] = copy(development)

    def all(self):
        with self._lock:
            keys = dict.fromkeys(development.task_key for development in self._developments.values())
            return [self._task(key) for key in keys]

    def open_development_on(self, machine):
        with self._lock:
            return next(
                (copy(development) for development in self._developments.values() if development.machine == machine and development.is_open()),
                None,
            )

    def development(self, development_id):
        with self._lock:
            development = self._developments.get(development_id)
            return copy(development) if development else None

    def _task(self, key):
        return Task(key, [copy(development) for development in self._developments.values() if development.task_key == key])

    def _check_unique(self, development):
        """Same rules as the unique indexes of the Postgres repository."""
        for other in self._developments.values():
            if other.id == development.id:
                continue
            if other.task_key == development.task_key and _blocks_task(other) and _blocks_task(development):
                raise TaskInProgress(development.task_key)
            if other.machine == development.machine and other.is_open() and development.is_open():
                raise MachineBusy(other.task_key)


def _blocks_task(development):
    return development.is_open() or development.is_completed()
