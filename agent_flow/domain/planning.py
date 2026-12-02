from dataclasses import dataclass, field

from agent_flow.domain.development import OPEN, Status
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.question import Question, Reply, check_reply


class NotOwner(Exception):
    def __init__(self, sprint_number: int):
        super().__init__(f"The planning of sprint {sprint_number} runs on another machine")


class WrongStatus(Exception):
    def __init__(self, sprint_number: int, status: Status):
        super().__init__(f"The planning of sprint {sprint_number} is {status}")


@dataclass
class Planning:
    """A sprint planning with a human: only the machine that started it can continue it."""

    id: str
    sprint_number: int
    machine: str
    capacity: int  # story points the team can complete in the sprint
    weeks: int
    status: Status = Status.RUNNING
    question: str | None = None
    questions: list[Question] = field(default_factory=list)
    outcome: str | None = None
    summary: str | None = None

    def __str__(self) -> str:
        return f"The planning of sprint {self.sprint_number}"

    def is_open(self) -> bool:
        return self.status in OPEN

    def is_completed(self) -> bool:
        return self.status == Status.FINISHED and self.outcome == COMPLETED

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
        """Raise InvalidReply if the reply does not fit what the planning is waiting for."""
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
            raise NotOwner(self.sprint_number)
        if self.status not in allowed:
            raise WrongStatus(self.sprint_number, self.status)
