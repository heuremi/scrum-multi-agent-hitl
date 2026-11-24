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


@dataclass
class StoryRun:
    """One conversation with the human about the stories of a backlog: generate, add or refine."""

    id: str
    backlog_id: str
    flow: Flow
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

    def answer(self) -> None:
        self._check(RunStatus.WAITING)
        self.status = RunStatus.RUNNING
        self.question = None

    def retry(self) -> None:
        """Running too: a run whose program died stays running, and only one person edits a backlog."""
        self._check(RunStatus.STOPPED, RunStatus.RUNNING)
        self.status = RunStatus.RUNNING

    def abandon(self) -> None:
        self._check(*OPEN)
        self.status = RunStatus.ABANDONED
        self.question = None

    def _check(self, *allowed: RunStatus) -> None:
        if self.status not in allowed:
            raise WrongRunStatus(self.backlog_id, self.status)
