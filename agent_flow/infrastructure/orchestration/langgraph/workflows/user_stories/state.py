from typing import TypedDict

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import UserStory

GENERATE = "generate"
ADD = "add"
REFINE = "refine"


class ReviewState(TypedDict):
    instruction: str
    context: str
    existing_stories: list[UserStory]
    in_review: list[UserStory]
    current_index: int


class StoriesState(ReviewState):
    backlog_id: str


class GenerateState(StoriesState):
    questions: list[str]


class AddState(StoriesState):
    request: str


class UserStoriesState(GenerateState, AddState):
    flow: str


def initial_stories_state(backlog: Backlog, in_review: list[UserStory] | None = None) -> StoriesState:
    return {
        "backlog_id": backlog.id,
        "instruction": backlog.instruction,
        "context": backlog.context,
        "existing_stories": backlog.stories,
        "in_review": in_review or [],
        "current_index": 0,
    }


def initial_generate_state(backlog: Backlog) -> GenerateState:
    return {**initial_stories_state(backlog), "flow": GENERATE, "questions": []}


def initial_add_state(backlog: Backlog, request: str) -> AddState:
    return {**initial_stories_state(backlog), "flow": ADD, "request": request}


def initial_refine_state(backlog: Backlog, story: UserStory) -> StoriesState:
    return {**initial_stories_state(backlog, [story]), "flow": REFINE}
