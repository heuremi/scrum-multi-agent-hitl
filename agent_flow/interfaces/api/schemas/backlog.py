from pydantic import BaseModel, ConfigDict, model_validator

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.question import Answer, Question, Reply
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

    @classmethod
    def from_backlog(cls, backlog: Backlog, machine: str) -> "BacklogResponse":
        return cls(
            instruction=backlog.instruction,
            context=backlog.context,
            product_goal=backlog.product_goal,
            stories=[StoryResponse.from_story(story) for story in backlog.stories],
            run=StoryRunResponse.from_run(backlog.current_run(), machine) if backlog.runs else None,
        )


class GenerateRequest(BaseModel):
    instruction: str
    context: str


class AddStoryRequest(BaseModel):
    request: str


class RefineStoryRequest(BaseModel):
    feedback: str


class AnswerRequest(BaseModel):
    """A text in answer, or, when the run asked with options, one answer per question in answers, in order."""

    answer: str | None = None
    answers: list[Answer] | None = None

    @model_validator(mode="after")
    def one_reply(self) -> "AnswerRequest":
        if (self.answer is None) == (self.answers is None):
            raise ValueError("send either answer or answers")
        return self

    def reply(self) -> Reply:
        return self.answer if self.answers is None else self.answers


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
