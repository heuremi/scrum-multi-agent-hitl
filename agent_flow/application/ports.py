from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.development import Development
from agent_flow.domain.records import Record
from agent_flow.domain.story import StoryDraft, UserStory
from agent_flow.domain.task import Task


class ChatModel(Protocol):
    @abstractmethod
    def ask(self, system: str, user: str) -> str: ...


class StoryTracker(Protocol):
    @abstractmethod
    def create_story(self, summary: str, description: str) -> str: ...


class Developer(Protocol):
    @abstractmethod
    def prepare_repo(self, task: str, feedback: str = "", session: str | None = None) -> AgentResult: ...

    @abstractmethod
    def plan(self, task: str, feedback: str = "", session: str | None = None) -> AgentResult: ...

    @abstractmethod
    def code(self, task: str, feedback: str = "", session: str | None = None) -> AgentResult: ...

    @abstractmethod
    def commit(self, session: str | None = None) -> AgentResult: ...


class ProductOwner(Protocol):
    @abstractmethod
    def analyze_context(self, instruction: str, context: str) -> list[str]:
        """Questions for the human before writing the stories (empty when the context is enough)."""
        ...

    @abstractmethod
    def generate_stories(self, instruction: str, context: str) -> list[StoryDraft]: ...

    @abstractmethod
    def refine_story(
        self,
        instruction: str,
        context: str,
        story: UserStory,
        approved: list[UserStory],
        new_answers: list[str],
        new_feedback: str,
    ) -> StoryDraft: ...

    @abstractmethod
    def add_story(self, instruction: str, context: str, approved: list[UserStory], request: str) -> StoryDraft: ...


class Workdir(Protocol):
    """The folder where the developer agent works."""

    path: str

    @abstractmethod
    def is_empty(self) -> bool: ...

    @abstractmethod
    def is_repository_root(self) -> bool: ...

    @abstractmethod
    def current_branch(self) -> str: ...

    @abstractmethod
    def uncommitted_changes(self) -> str: ...

    @abstractmethod
    def clone(self, url: str) -> tuple[bool, str]: ...


# Values of SessionStatus.state.
WAITING = "waiting"
STOPPED = "stopped"  # closed while an agent was working; resume repeats that step
FINISHED = "finished"
NOT_FOUND = "not_found"


@dataclass
class SessionStatus:
    """What an interface needs to know about a session.

    question: text shown to the human (only when state is WAITING).
    outcome: machine-readable result code (only when state is FINISHED).
    summary: human-readable result (only when state is FINISHED).
    """

    thread_id: str
    state: str
    question: str | None = None
    outcome: str | None = None
    summary: str | None = None


class SessionService(Protocol):
    """Contract used by every interface to drive a session."""

    @abstractmethod
    def start(self, issue_key: str) -> SessionStatus:
        """Create a new session for a normalized issue key. Its id is in the returned SessionStatus.thread_id."""
        ...

    @abstractmethod
    def status(self, thread_id: str) -> SessionStatus: ...

    @abstractmethod
    def resume(self, thread_id: str, reply: str | None = None) -> SessionStatus:
        """Answer the question (WAITING) or repeat the stopped step (STOPPED); raise ValueError otherwise."""
        ...

    @abstractmethod
    def records(self, thread_id: str) -> list[Record]:
        """Records of a finished session; raise ValueError otherwise."""
        ...


class TaskRepository(Protocol):
    @abstractmethod
    def get(self, key: str) -> Task:
        """The task with its developments, or a task without developments if it is new."""
        ...

    @abstractmethod
    def save(self, task: Task) -> None:
        """Raise TaskInProgress or MachineBusy if another development got there first."""
        ...

    @abstractmethod
    def all(self) -> list[Task]:
        """Tasks with at least one development."""
        ...

    @abstractmethod
    def open_development_on(self, machine: str) -> Development | None: ...


@dataclass
class WaitingForAnswer:
    question: str


@dataclass
class Finished:
    outcome: str
    summary: str


# How a step of a development ends.
StepResult = WaitingForAnswer | Finished


class DevelopmentWorkflow(Protocol):
    """Runs the steps of a development; each call returns when the step ends."""

    @abstractmethod
    def start(self, development_id: str, task_key: str) -> StepResult: ...

    @abstractmethod
    def answer(self, development_id: str, answer: str) -> StepResult: ...

    @abstractmethod
    def retry(self, development_id: str) -> StepResult:
        """Repeat the step that was cut."""
        ...

    @abstractmethod
    def records(self, development_id: str) -> list[Record]: ...
