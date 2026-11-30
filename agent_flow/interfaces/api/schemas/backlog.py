from pydantic import BaseModel

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import UserStory
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun


class StoryRunResponse(BaseModel):
    id: str
    flow: Flow
    status: RunStatus
    question: str | None
    summary: str | None
    mine: bool

    @classmethod
    def from_run(cls, run: StoryRun, machine: str) -> "StoryRunResponse":
        return cls(
            id=run.id,
            flow=run.flow,
            status=run.status,
            question=run.question,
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
    answer: str
