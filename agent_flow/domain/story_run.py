from dataclasses import dataclass, field
from enum import StrEnum

from agent_flow.domain.question import Question, Reply, check_reply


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
    def __init__(self, status: RunStatus):
        super().__init__(f"The run is {status}")


class NotRunOwner(Exception):
    def __init__(self):
        super().__init__("The run was started on another machine")


class StoriesAlreadySaved(Exception):
    def __init__(self):
        super().__init__("The stories of the run are already saved: retry it to finish sending them to the tracker")


@dataclass
class StoryRun:
    """One conversation with the human about the stories of a backlog: generate, add or refine.

    Only the machine that started it can answer, retry or abandon it. When the human has reviewed
    the stories, they are saved in the backlog and the run stays running until the tracker has the
    approved ones: to_track is None until then, and after that holds the ids still to send.
    While it waits, questions holds what the agent asked with options; when it is empty, the
    question is answered with a text.
    """

    id: str
    backlog_id: str
    flow: Flow
    machine: str
    status: RunStatus = RunStatus.RUNNING
    question: str | None = None
    questions: list[Question] = field(default_factory=list)
    summary: str | None = None
    to_track: list[str] | None = None

    def is_open(self) -> bool:
        return self.status in OPEN

    def wait_for_answer(self, question: str, questions: list[Question] | None = None) -> None:
        self.status = RunStatus.WAITING
        self.question = question
        self.questions = list(questions or [])

    def stories_saved(self) -> bool:
        return self.to_track is not None

    def save_stories(self, to_track: list[str], summary: str) -> None:
        """The reviewed stories are in the backlog; these ones still have to go to the tracker."""
        self.to_track = list(to_track)
        self.summary = summary

    def tracked(self, story_id: str, line: str) -> None:
        """The tracker is done with this story; the line goes to the summary."""
        self.to_track.remove(story_id)
        self.summary = "\n".join(part for part in (self.summary, line) if part)

    def finish(self) -> None:
        self.status = RunStatus.FINISHED
        self._clear_question()

    def stop(self) -> None:
        self.status = RunStatus.STOPPED

    def answer(self, machine: str, reply: Reply) -> None:
        """Raise InvalidReply if the reply does not fit what the run is waiting for."""
        self._check(machine, RunStatus.WAITING)
        check_reply(self.questions, reply)
        self.status = RunStatus.RUNNING
        self._clear_question()

    def retry(self, machine: str) -> None:
        """Only a stopped run: a running one is still working (a run whose program died is stopped on the next start)."""
        self._check(machine, RunStatus.STOPPED)
        self.status = RunStatus.RUNNING

    def abandon(self, machine: str) -> None:
        """Not while it runs (the step would save its stories after the run was closed),
        and not once its stories are saved (retry it to finish sending them to the tracker)."""
        self._check(machine, RunStatus.WAITING, RunStatus.STOPPED)
        if self.stories_saved():
            raise StoriesAlreadySaved()
        self.status = RunStatus.ABANDONED
        self._clear_question()

    def _clear_question(self) -> None:
        self.question = None
        self.questions = []

    def _check(self, machine: str, *allowed: RunStatus) -> None:
        if machine != self.machine:
            raise NotRunOwner()
        if self.status not in allowed:
            raise WrongRunStatus(self.status)
