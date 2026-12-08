from dataclasses import dataclass, field
from datetime import date, timedelta

from agent_flow.domain.development import Status
from agent_flow.domain.planning import Planning, WrongStatus


class SprintAlreadyPlanned(Exception):
    def __init__(self, number: int):
        super().__init__(f"Sprint {number} already has a completed planning")


class PlanningInProgress(Exception):
    def __init__(self, number: int):
        super().__init__(f"Sprint {number} already has an open planning")


class NoPlanning(Exception):
    def __init__(self, number: int | None = None):
        super().__init__("No sprint planning has been started" if number is None else f"Sprint {number} has no planning")


class NotPlanned(Exception):
    def __init__(self, number: int):
        super().__init__(f"Sprint {number} has no completed planning yet")


class SprintNotFinished(Exception):
    def __init__(self, number: int, pending: list[str]):
        super().__init__(f"Sprint {number} still has tasks to complete: {', '.join(pending)}")


class NotPublished(Exception):
    def __init__(self, number: int):
        super().__init__(f"Sprint {number} was planned before the Developer published sprints, so its tasks are unknown")


class PartlyPublished(Exception):
    def __init__(self, number: int):
        super().__init__(f"Sprint {number} is partly published: retry to finish publishing it")


class EmptyBacklog(Exception):
    def __init__(self):
        super().__init__("The product backlog has no stories to plan")


class NoSprintPlanned(Exception):
    def __init__(self):
        super().__init__("No sprint has been planned: plan a sprint before developing its tasks")


class NotInSprint(Exception):
    def __init__(self, key: str, number: int):
        super().__init__(f"{key} is not a task of sprint {number}")


class NotPositive(ValueError):
    def __init__(self, name: str, value):
        super().__init__(f"The {name} must be a positive whole number, not {value!r}")


@dataclass
class Sprint:
    number: int
    tracker_id: str | None = None  # the sprint's id in the tracker, once published
    sprint_backlog: dict[str, list[str]] = field(default_factory=dict)  # story key -> keys of its tasks
    plannings: list[Planning] = field(default_factory=list)

    def start_planning(self, planning_id: str, machine: str, capacity: int, weeks: int) -> Planning:
        if self.is_planned():
            raise SprintAlreadyPlanned(self.number)
        if self.open_planning():
            raise PlanningInProgress(self.number)
        for name, value in (("capacity", capacity), ("number of weeks", weeks)):
            if not isinstance(value, int) or value <= 0:
                raise NotPositive(name, value)
        planning = Planning(id=planning_id, sprint_number=self.number, machine=machine, capacity=capacity, weeks=weeks)
        self.plannings.append(planning)
        return planning

    def current_planning(self) -> Planning:
        if not self.plannings:
            raise NoPlanning(self.number)
        return self.plannings[-1]

    def abandon_planning(self, machine: str) -> Planning:
        """Once publishing started, only a retry can finish the sprint."""
        planning = self.current_planning()
        if self.tracker_id is not None and not self.is_planned():
            raise PartlyPublished(self.number)
        planning.abandon(machine)
        return planning

    def last_finished_planning(self) -> Planning:
        """The last planning that finished, completed or not."""
        finished = [planning for planning in self.plannings if planning.status == Status.FINISHED]
        if not finished:
            planning = self.current_planning()
            raise WrongStatus(self.number, planning.status)
        return finished[-1]

    def is_planned(self) -> bool:
        return any(planning.is_completed() for planning in self.plannings)

    def published_planning(self) -> Planning:
        """The completed planning, once it published the sprint; plannings older than the publication did not."""
        completed = next((planning for planning in self.plannings if planning.is_completed()), None)
        if completed is None:
            raise NotPlanned(self.number)
        if self.tracker_id is None:
            raise NotPublished(self.number)
        return completed

    def open_planning(self) -> Planning | None:
        return next((planning for planning in self.plannings if planning.is_open()), None)

    def tasks_of(self, story_key: str) -> list[str]:
        return self.sprint_backlog.get(story_key, [])

    def add_task(self, story_key: str, task_key: str) -> None:
        self.sprint_backlog.setdefault(story_key, []).append(task_key)

    def task_keys(self) -> list[str]:
        return [key for keys in self.sprint_backlog.values() for key in keys]

    def pending_tasks(self, done: set[str]) -> list[str]:
        """The keys of its tasks that are not done, in order."""
        return [key for key in self.task_keys() if key not in done]


def sprint_to_plan(current: Sprint | None) -> Sprint:
    """The sprint the next planning is for: the current one, or the next one if it is already planned."""
    if current is None:
        return Sprint(1)
    if current.is_planned():
        return Sprint(current.number + 1)
    return current


def last_planned_number(current: Sprint | None) -> int | None:
    """The last sprint with a completed planning: the one before current while current is being planned."""
    if current is None:
        return None
    if current.is_planned():
        return current.number
    return current.number - 1 or None


def sprint_dates(start: date, weeks: int) -> tuple[date, date]:
    return start, start + timedelta(weeks=weeks)
