import threading
from copy import copy, deepcopy

from agent_flow.application.ports import SprintRepository
from agent_flow.domain.planning import Planning
from agent_flow.domain.sprint import PlanningInProgress, Sprint, SprintAlreadyPlanned


class MemorySprintRepository(SprintRepository):
    """Keeps the sprints in dictionaries; they are lost when the program closes."""

    def __init__(self):
        self._sprints: dict[int, Sprint] = {}  # by number, without their plannings
        self._plannings: dict[str, Planning] = {}  # by id, in creation order
        self._lock = threading.Lock()

    def current(self):
        with self._lock:
            if not self._sprints:
                return None
            return self._sprint(max(self._sprints))

    def get(self, number):
        with self._lock:
            return self._sprint(number) if number in self._sprints else None

    def save(self, sprint):
        with self._lock:
            for planning in sprint.plannings:
                self._check_unique(planning)
            self._sprints[sprint.number] = Sprint(sprint.number, sprint.tracker_id, deepcopy(sprint.sprint_backlog))
            for planning in sprint.plannings:
                self._plannings[planning.id] = copy(planning)

    def open_planning_on(self, machine):
        with self._lock:
            return next(
                (copy(planning) for planning in self._plannings.values() if planning.machine == machine and planning.is_open()),
                None,
            )

    def planning(self, planning_id):
        with self._lock:
            planning = self._plannings.get(planning_id)
            return copy(planning) if planning else None

    def _sprint(self, number):
        stored = self._sprints[number]
        plannings = [copy(planning) for planning in self._plannings.values() if planning.sprint_number == number]
        return Sprint(number, stored.tracker_id, deepcopy(stored.sprint_backlog), plannings)

    def _check_unique(self, planning):
        """Same rule as the unique index of the Postgres repository: one open or completed planning per sprint."""
        for other in self._plannings.values():
            if other.id == planning.id or other.sprint_number != planning.sprint_number:
                continue
            if _blocks_sprint(other) and _blocks_sprint(planning):
                if other.is_completed():
                    raise SprintAlreadyPlanned(planning.sprint_number)
                raise PlanningInProgress(planning.sprint_number)


def _blocks_sprint(planning):
    return planning.is_open() or planning.is_completed()
