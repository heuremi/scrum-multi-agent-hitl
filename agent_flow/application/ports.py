from abc import abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.development import Development, DevelopmentEvent, Stage
from agent_flow.domain.planning import Planning
from agent_flow.domain.pull_request import PullRequestState
from agent_flow.domain.question import Answer, AskedQuestion, Question, Reply
from agent_flow.domain.records import Record
from agent_flow.domain.sprint import Sprint
from agent_flow.domain.sprint_plan import BacklogItem, SprintPlan
from agent_flow.domain.story import StoryDraft, UserStory
from agent_flow.domain.survey import Questionnaire, SurveyFlow, SurveyResponse
from agent_flow.domain.task import Task


class ChatModel(Protocol):
    @abstractmethod
    def ask(self, system: str, user: str) -> str: ...


class StoryTrackerError(Exception):
    """The story tracker could not do what was asked."""


class TaskTracker(Protocol):
    @abstractmethod
    def is_done(self, key: str) -> bool:
        """Whether the task is done in the tracker; raises StoryTrackerError when it cannot be read."""
        ...


class ProductBacklog(Protocol):
    """The product backlog as the story tracker has it."""

    @abstractmethod
    def items(self) -> list[BacklogItem]:
        """The stories that are not done and not in an open or future sprint, in the backlog's order."""
        ...


class UnreadableDocument(Exception):
    """The document has no text to read, or it is damaged."""


class DocumentReader(Protocol):
    """Reads the text of a document a person uploads."""

    @abstractmethod
    def text(self, content: bytes) -> str:
        """The document's text; raises UnreadableDocument when it has none."""
        ...


class ConnectionNotConfigured(Exception):
    """The settings a connection needs are missing."""


class Connection(Protocol):
    """An outside service the agents use."""

    id: str
    name: str

    @abstractmethod
    def check(self) -> None:
        """Raise ConnectionNotConfigured if its settings are missing, and any other error if the service does not accept it."""
        ...


class BacklogRepository(Protocol):
    """The backlog of the group: there is only one."""

    @abstractmethod
    def get(self) -> Backlog | None:
        """None if the backlog was not generated yet."""
        ...

    @abstractmethod
    def save(self, backlog: Backlog) -> None: ...


class PullRequestUnreadable(Exception):
    """The pull request could not be read; the message says why and what to do."""


class PullRequests(Protocol):
    @abstractmethod
    def read(self, address: str) -> PullRequestState:
        """The pull request and its reviews, read together; raises PullRequestUnreadable."""
        ...

    @abstractmethod
    def open_for_branch(self, remote: str, branch: str) -> PullRequestState | None:
        """The open pull request of the branch, without its reviews; None when there is none."""
        ...


class Developer(Protocol):
    @abstractmethod
    def prepare_repo(self, task: str, feedback: str = "", session: str | None = None) -> AgentResult[str]: ...

    @abstractmethod
    def plan(
        self,
        task: str,
        feedback: str = "",
        session: str | None = None,
        answers: list[AskedQuestion] | None = None,
        questions_left: int = 0,
    ) -> AgentResult[str]:
        """With answers, the step goes on in the same session with the human's answers to the questions it asked; pending_questions in the result are questions it waits on."""
        ...

    @abstractmethod
    def code(
        self,
        task: str,
        feedback: str = "",
        session: str | None = None,
        answers: list[AskedQuestion] | None = None,
        questions_left: int = 0,
    ) -> AgentResult[str]:
        """With answers, the step goes on in the same session with the human's answers to the questions it asked; pending_questions in the result are questions it waits on."""
        ...

    @abstractmethod
    def commit(self, session: str | None = None) -> AgentResult[str]: ...

    @abstractmethod
    def move_to_done(self, task: str, session: str | None = None) -> AgentResult[str]:
        """Move the task to done in the tracker, now that its pull request is merged."""
        ...

    @abstractmethod
    def list_requested_changes(self, task: str, pull_request: str, session: str | None = None) -> AgentResult[str]:
        """List every change the reviewers asked; the output is the feedback for the next code attempt."""
        ...

    @abstractmethod
    def estimate(
        self,
        goal: str,
        candidates: list[BacklogItem],
        capacity: int,
        feedback: str = "",
        session: str | None = None,
        answers: list[AskedQuestion] | None = None,
        questions_left: int = 0,
    ) -> AgentResult[str]:
        """Give story points to the candidates and select the ones that fit, ending with a Selection as JSON; answers and pending_questions work as in plan."""
        ...

    @abstractmethod
    def break_down(
        self,
        story: BacklogItem,
        story_points: float,
        feedback: str = "",
        session: str | None = None,
        answers: list[AskedQuestion] | None = None,
        questions_left: int = 0,
    ) -> AgentResult[str]:
        """Break the story into tasks, ending with {"tasks": [TaskDraft, ...]} as JSON; answers and pending_questions work as in plan."""
        ...

    @abstractmethod
    def publish_sprint(
        self,
        plan: SprintPlan,
        sprint_name: str,
        sprint_start: date,
        sprint_end: date,
        feedback: str = "",
        session: str | None = None,
    ) -> AgentResult[str]:
        """Publish the approved plan in the story tracker; the output ends with the sprint id and the task keys as JSON."""
        ...


class AskHuman(Protocol):
    """Shows an agent's questions to the human and returns one answer per question, in order.

    It may pause the flow by raising instead of returning: the agent's call is then run again once the
    human answered, so an agent that asks must resume from the steps it already did, not start over.
    """

    @abstractmethod
    def __call__(self, questions: list[Question]) -> list[Answer]: ...


class ProductOwner(Protocol):
    """Each method returns its answer in AgentResult.output, with the model and the tokens it used.

    A run that does not give an answer raises instead of returning success=False.
    The tasks that write or analyze stories may ask the human while they work: the questions and
    the answers are in AgentResult.asked.
    """

    @abstractmethod
    def analyze_context(self, instruction: str, context: str) -> AgentResult[None]:
        """Ask the human what the context is missing to write the stories; it asks nothing when the context is enough."""
        ...

    @abstractmethod
    def propose_product_goal(
        self, instruction: str, context: str, previous: str | None, feedback: str
    ) -> AgentResult[str]:
        """The Product Goal; previous and feedback are set when it proposes again."""
        ...

    @abstractmethod
    def generate_stories(self, instruction: str, context: str, product_goal: str) -> AgentResult[list[StoryDraft]]: ...

    @abstractmethod
    def refine_story(
        self,
        instruction: str,
        context: str,
        product_goal: str,
        story: UserStory,
        approved: list[UserStory],
        new_feedback: str,
    ) -> AgentResult[StoryDraft]: ...

    @abstractmethod
    def add_story(
        self, instruction: str, context: str, product_goal: str, approved: list[UserStory], request: str
    ) -> AgentResult[StoryDraft]: ...

    @abstractmethod
    def publish_stories(self, stories: list[UserStory]) -> AgentResult[dict[str, str]]:
        """Create the new stories and update the ones with a key in the story tracker; return each key by story id."""
        ...

    @abstractmethod
    def propose_goal(
        self, backlog: list[BacklogItem], capacity: int, product_goal: str, previous: str | None, feedback: str
    ) -> AgentResult[str]:
        """The sprint goal, a step toward the product goal; previous and feedback are set when it proposes again."""
        ...

    @abstractmethod
    def propose_candidates(
        self, backlog: list[BacklogItem], goal: str, capacity: int, previous: list[str] | None, feedback: str
    ) -> AgentResult[list[str]]:
        """The keys of the backlog stories that serve the approved goal."""
        ...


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
    def head_commit(self) -> str:
        """The commit checked out; "" when there is none."""
        ...

    @abstractmethod
    def remote_url(self) -> str:
        """The URL of origin; "" when there is none."""
        ...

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

    @abstractmethod
    def development(self, development_id: str) -> Development | None: ...


class DevelopmentHistory(Protocol):
    """What happened in each development, in order: the developer agent's work and its talk with the human."""

    @abstractmethod
    def follow(self, development_id: str) -> None:
        """The developer agent's next events belong to this development."""
        ...

    @abstractmethod
    def add(self, development_id: str, event: DevelopmentEvent) -> None: ...

    @abstractmethod
    def events(self, development_id: str, start: int = 0) -> list[DevelopmentEvent]:
        """The events of the development from position start on."""
        ...


@dataclass
class WaitingForAnswer:
    """questions holds what the agent asked with options, one answer each; when it is empty, the question is answered with a text."""

    question: str
    questions: list[Question] = field(default_factory=list)


@dataclass
class Finished:
    outcome: str
    summary: str


# How a step of a development or a planning ends.
StepResult = WaitingForAnswer | Finished


class DevelopmentWorkflow(Protocol):
    """Runs the steps of a development; each call returns when the step ends and calls on_stage when a stage begins."""

    @abstractmethod
    def start(self, development_id: str, task_key: str, on_stage: Callable[[Stage], None]) -> StepResult: ...

    @abstractmethod
    def answer(self, development_id: str, reply: Reply, on_stage: Callable[[Stage], None]) -> StepResult: ...

    @abstractmethod
    def retry(self, development_id: str, on_stage: Callable[[Stage], None]) -> StepResult:
        """Repeat the step that was cut."""
        ...

    @abstractmethod
    def records(self, development_id: str) -> list[Record]: ...

    @abstractmethod
    def pull_request(self, development_id: str) -> str | None:
        """The address of the pull request the development opened; None before it opens one."""
        ...


class SprintRepository(Protocol):
    @abstractmethod
    def current(self) -> Sprint | None:
        """The sprint with the highest number, or None before the first planning."""
        ...

    @abstractmethod
    def get(self, number: int) -> Sprint | None: ...

    @abstractmethod
    def save(self, sprint: Sprint) -> None:
        """Raise PlanningInProgress or SprintAlreadyPlanned if another planning got there first."""
        ...

    @abstractmethod
    def open_planning_on(self, machine: str) -> Planning | None: ...

    @abstractmethod
    def planning(self, planning_id: str) -> Planning | None: ...


@dataclass
class PublishedSprint:
    """What the Developer published in the story tracker at the end of a completed planning, and the sprint's dates."""

    sprint_id: str
    sprint_backlog: dict[str, list[str]]  # story key -> keys of its tasks
    start: date
    end: date


class PlanningWorkflow(Protocol):
    """Runs the steps of a sprint planning; each call returns when the step ends."""

    @abstractmethod
    def start(
        self,
        planning_id: str,
        backlog: list[BacklogItem],
        capacity: int,
        sprint_name: str,
        sprint_start: date,
        sprint_end: date,
        product_goal: str,
    ) -> StepResult: ...

    @abstractmethod
    def answer(self, planning_id: str, reply: Reply) -> StepResult: ...

    @abstractmethod
    def retry(self, planning_id: str) -> StepResult:
        """Repeat the step that was cut."""
        ...

    @abstractmethod
    def records(self, planning_id: str) -> list[Record]: ...

    @abstractmethod
    def publication(self, planning_id: str) -> PublishedSprint | None:
        """What the Developer published in a planning that finished as completed.

        None for a planning that the Developer did not publish, such as one older than the publication.
        """
        ...


@dataclass
class StoriesReviewed:
    context: str
    new_stories: list[UserStory]
    refined_stories: list[UserStory]
    published: dict[str, str] = field(default_factory=dict)  # story id -> its key in the story tracker
    product_goal: str = ""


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
    def answer(self, run_id: str, reply: Reply) -> StoryStep: ...

    @abstractmethod
    def retry(self, run_id: str) -> StoryStep:
        """Repeat the step that was cut; a run that already ended returns its result again."""
        ...

    @abstractmethod
    def records(self, run_id: str) -> list[Record]:
        """What the Product Owner and the human did in the run.

        Complete only once the run ended: the records of a step reach the run when its part of the flow ends.
        A run older than the records has none, or only the ones of the steps it ran after they existed.
        """
        ...


class Questionnaires(Protocol):
    """The questionnaire each flow asks after its sessions."""

    @abstractmethod
    def get(self, flow: SurveyFlow) -> Questionnaire: ...


class SurveyRepository(Protocol):
    """The survey responses, one per session and moment."""

    @abstractmethod
    def add(self, response: SurveyResponse) -> None:
        """Raise SurveyAlreadyAnswered if the session already answered at that moment."""
        ...

    @abstractmethod
    def of_session(self, session_id: str) -> list[SurveyResponse]:
        """In the order they were given."""
        ...
