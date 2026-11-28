from dataclasses import dataclass
from enum import StrEnum

from agent_flow.domain.outcomes import COMPLETED


class Status(StrEnum):
    RUNNING = "running"
    WAITING = "waiting"
    STOPPED = "stopped"
    FINISHED = "finished"
    ABANDONED = "abandoned"


OPEN = {Status.RUNNING, Status.WAITING, Status.STOPPED}


class Stage(StrEnum):
    """The part of the flow a development is in, in order."""

    PREPARE_REPO = "prepare_repo"
    PLAN = "plan"
    CODE = "code"


class EventKind(StrEnum):
    RUN = "run"
    TEXT = "text"
    TOOL = "tool"
    ERROR = "error"
    QUESTION = "question"
    ANSWER = "answer"
    RETRY = "retry"
    RESULT = "result"


@dataclass(frozen=True)
class DevelopmentEvent:
    """One entry of a development's history: what the developer agent did or what it talked about with the human."""

    kind: EventKind
    title: str
    detail: str = ""


class NotOwner(Exception):
    def __init__(self, task_key: str):
        super().__init__(f"The development of {task_key} runs on another machine")


class WrongStatus(Exception):
    def __init__(self, task_key: str, status: Status):
        super().__init__(f"The development of {task_key} is {status}")


class MachineBusy(Exception):
    def __init__(self, task_key: str):
        super().__init__(f"This machine is already developing {task_key}")


@dataclass
class Development:
    id: str
    task_key: str
    machine: str
    status: Status = Status.RUNNING
    stage: Stage | None = None
    question: str | None = None
    outcome: str | None = None
    summary: str | None = None

    def is_open(self) -> bool:
        return self.status in OPEN

    def is_completed(self) -> bool:
        return self.status == Status.FINISHED and self.outcome == COMPLETED

    def enter(self, stage: Stage) -> None:
        self.stage = stage

    def wait_for_answer(self, question: str) -> None:
        self.status = Status.WAITING
        self.question = question

    def finish(self, outcome: str, summary: str) -> None:
        self.status = Status.FINISHED
        self.outcome = outcome
        self.summary = summary

    def stop(self) -> None:
        self.status = Status.STOPPED

    def answer(self, machine: str) -> None:
        self._check(machine, Status.WAITING)
        self.status = Status.RUNNING
        self.question = None

    def retry(self, machine: str) -> None:
        self._check(machine, Status.STOPPED)
        self.status = Status.RUNNING

    def abandon(self, machine: str) -> None:
        self._check(machine, Status.WAITING, Status.STOPPED)
        self.status = Status.ABANDONED
        self.question = None

    def _check(self, machine: str, *allowed: Status) -> None:
        if machine != self.machine:
            raise NotOwner(self.task_key)
        if self.status not in allowed:
            raise WrongStatus(self.task_key, self.status)
