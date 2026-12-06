from dataclasses import dataclass, field
from enum import StrEnum

from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.question import Question, Reply, check_reply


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
    PULL_REQUEST_REVIEW = "pull_request_review"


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
    questions: list[Question] = field(default_factory=list)
    outcome: str | None = None
    summary: str | None = None
    pull_request: str | None = None  # the address of the pull request it opened

    def is_open(self) -> bool:
        return self.status in OPEN

    def is_completed(self) -> bool:
        return self.status == Status.FINISHED and self.outcome == COMPLETED

    def enter(self, stage: Stage) -> None:
        self.stage = stage

    def wait_for_answer(self, question: str, questions: list[Question] | None = None) -> None:
        self.status = Status.WAITING
        self.question = question
        self.questions = list(questions or [])

    def finish(self, outcome: str, summary: str) -> None:
        self.status = Status.FINISHED
        self.outcome = outcome
        self.summary = summary

    def stop(self) -> None:
        self.status = Status.STOPPED

    def answer(self, machine: str, reply: Reply) -> None:
        """Raise InvalidReply if the reply does not fit what the development is waiting for."""
        self._check(machine, Status.WAITING)
        check_reply(self.questions, reply)
        self.status = Status.RUNNING
        self._clear_question()

    def retry(self, machine: str) -> None:
        self._check(machine, Status.STOPPED)
        self.status = Status.RUNNING

    def abandon(self, machine: str) -> None:
        self._check(machine, Status.WAITING, Status.STOPPED)
        self.status = Status.ABANDONED
        self._clear_question()

    def _clear_question(self) -> None:
        self.question = None
        self.questions = []

    def _check(self, machine: str, *allowed: Status) -> None:
        if machine != self.machine:
            raise NotOwner(self.task_key)
        if self.status not in allowed:
            raise WrongStatus(self.task_key, self.status)
