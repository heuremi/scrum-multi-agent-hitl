from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.development import Development
from agent_flow.domain.records import Record
from agent_flow.domain.story import StoryDraft, UserStory
from agent_flow.domain.task import Task


class ChatModel(Protocol):
    @abstractmethod
    def ask(self, system: str, user: str) -> str: ...


class StoryTracker(Protocol):
    @abstractmethod
    def create_story(self, summary: str, description: str) -> str:
        """Return the key of the new issue."""
        ...

    @abstractmethod
    def update_story(self, key: str, summary: str, description: str) -> None: ...


class BacklogRepository(Protocol):
    """The backlog of the group: there is only one."""

    @abstractmethod
    def get(self) -> Backlog | None:
        """None if the backlog was not generated yet."""
        ...

    @abstractmethod
    def save(self, backlog: Backlog) -> None: ...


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


@dataclass
class StoriesReviewed:
    context: str
    new_stories: list[UserStory]
    refined_stories: list[UserStory]


StoryStep = WaitingForAnswer | StoriesReviewed


class StoryWorkflow(Protocol):
    """Talks with the human and the Product Owner until every story of the run is reviewed.

    It never saves anything: the caller saves what the run returns.
    """

    @abstractmethod
    def generate(self, run_id: str, backlog: Backlog) -> StoryStep:
        """Write the stories of an empty backlog."""
        ...

    @abstractmethod
    def add(self, run_id: str, backlog: Backlog, request: str) -> StoryStep:
        """Write one new story for the backlog, as the human asked."""
        ...

    @abstractmethod
    def refine(self, run_id: str, backlog: Backlog, story: UserStory) -> StoryStep:
        """Refine a story of the backlog, already reopened with the human's feedback."""
        ...

    @abstractmethod
    def answer(self, run_id: str, reply: str) -> StoryStep: ...

    @abstractmethod
    def retry(self, run_id: str) -> StoryStep:
        """Repeat the step that was cut; a run that already ended returns its result again."""
        ...
