import base64
import binascii

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent_flow.application.ports import UnreadableDocument
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.question import Question
from agent_flow.domain.story import UserStory
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun


class StoryRunResponse(BaseModel):
    """questions holds what the agent asked with options; when it is empty, the question is answered with a text."""

    id: str
    flow: Flow
    status: RunStatus
    question: str | None
    questions: list[Question]
    summary: str | None
    mine: bool

    @classmethod
    def from_run(cls, run: StoryRun, machine: str) -> "StoryRunResponse":
        return cls(
            id=run.id,
            flow=run.flow,
            status=run.status,
            question=run.question,
            questions=run.questions,
            summary=run.summary,
            mine=run.machine == machine,
        )


class StoryResponse(BaseModel):
    """What the human sees of a story; the review history stays in the backlog."""

    id: str
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[str]
    source: str
    open_questions: list[str]
    status: str
    tracker_key: str

    @classmethod
    def from_story(cls, story: UserStory) -> "StoryResponse":
        return cls(**{name: story[name] for name in cls.model_fields})


class BacklogResponse(BaseModel):
    """The backlog with its current run (None if it never had one)."""

    instruction: str
    context: str
    product_goal: str
    stories: list[StoryResponse]
    run: StoryRunResponse | None
    kickoff_done: bool

    @classmethod
    def from_backlog(cls, backlog: Backlog, machine: str) -> "BacklogResponse":
        return cls(
            instruction=backlog.instruction,
            context=backlog.context,
            product_goal=backlog.product_goal,
            stories=[StoryResponse.from_story(story) for story in backlog.stories],
            run=StoryRunResponse.from_run(backlog.current_run(), machine) if backlog.runs else None,
            kickoff_done=backlog.kickoff_done(),
        )


MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_BASE64 = 4 * -(-MAX_DOCUMENT_BYTES // 3)


class GenerateRequest(BaseModel):
    """context is the pasted text; document is a PDF in base64 whose text becomes the context. One or the other."""

    instruction: str
    context: str | None = None
    document: str | None = Field(default=None, max_length=MAX_DOCUMENT_BASE64)

    @model_validator(mode="after")
    def one_source(self) -> "GenerateRequest":
        if (self.context is None) == (self.document is None):
            raise ValueError("Send the context or a document, one of the two")
        return self

    def document_bytes(self) -> bytes | None:
        if self.document is None:
            return None
        try:
            return base64.b64decode(self.document, validate=True)
        except binascii.Error as error:
            raise UnreadableDocument("The document is not valid base64") from error


class AddStoryRequest(BaseModel):
    request: str


class RefineStoryRequest(BaseModel):
    feedback: str


class FlowMetricsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    runs: int
    tokens: dict[str, int]
    total_tokens: int
    duration_s: float
    human_clarifications: int


class StoriesMetricsResponse(FlowMetricsResponse):
    stories_reviewed: int
    story_acceptance_rate: float | None
    story_rejection_rate: float | None
    story_limit_rate: float | None


class GenerateMetricsResponse(StoriesMetricsResponse):
    product_goal_iterations: int | None
    product_goal_approved: bool | None


class RefineMetricsResponse(FlowMetricsResponse):
    refined_versions: int
    refinement_acceptance_rate: float | None
    average_refinements_to_approve: float | None


class StoryRefinementsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    story: str
    refinements: int


class BacklogMetricsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    generate: GenerateMetricsResponse
    add: StoriesMetricsResponse
    refine: RefineMetricsResponse
    stories: list[StoryRefinementsResponse]
