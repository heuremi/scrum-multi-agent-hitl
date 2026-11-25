from dataclasses import dataclass
from enum import StrEnum


class Flow(StrEnum):
    GENERATE = "generate"
    ADD = "add"
    REFINE = "refine"


class RunStatus(StrEnum):
    RUNNING = "running"
    WAITING = "waiting"
    STOPPED = "stopped"
    FINISHED = "finished"
    ABANDONED = "abandoned"


OPEN = {RunStatus.RUNNING, RunStatus.WAITING, RunStatus.STOPPED}


class WrongRunStatus(Exception):
    def __init__(self, backlog_id: str, status: RunStatus):
        super().__init__(f"The run of backlog {backlog_id} is {status}")


class NotRunOwner(Exception):
    def __init__(self, backlog_id: str):
        super().__init__(f"The run of backlog {backlog_id} runs on another machine")


@dataclass
class StoryRun:
    """One conversation with the human about the stories of a backlog: generate, add or refine.

    Only the machine that started it can answer, retry or abandon it.
    """

    id: str
    backlog_id: str
    flow: Flow
    machine: str
    status: RunStatus = RunStatus.RUNNING
    question: str | None = None
    summary: str | None = None

    def is_open(self) -> bool:
        return self.status in OPEN

    def wait_for_answer(self, question: str) -> None:
        self.status = RunStatus.WAITING
        self.question = question

    def finish(self, summary: str) -> None:
        self.status = RunStatus.FINISHED
        self.question = None
        self.summary = summary

    def stop(self) -> None:
        self.status = RunStatus.STOPPED

    def answer(self, machine: str) -> None:
        self._check(machine, RunStatus.WAITING)
        self.status = RunStatus.RUNNING
        self.question = None

    def retry(self, machine: str) -> None:
        """Only a stopped run: a running one is still working (a run whose program died is stopped on the next start)."""
        self._check(machine, RunStatus.STOPPED)
        self.status = RunStatus.RUNNING

    def abandon(self, machine: str) -> None:
        """Not while it runs: the step would save its stories after the run was closed."""
        self._check(machine, RunStatus.WAITING, RunStatus.STOPPED)
        self.status = RunStatus.ABANDONED
        self.question = None

    def _check(self, machine: str, *allowed: RunStatus) -> None:
        if machine != self.machine:
            raise NotRunOwner(self.backlog_id)
        if self.status not in allowed:
            raise WrongRunStatus(self.backlog_id, self.status)
