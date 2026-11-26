from typing import TypedDict

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import UserStory
from agent_flow.domain.story_run import Flow


class ReviewState(TypedDict):
    instruction: str
    context: str
    existing_stories: list[UserStory]
    in_review: list[UserStory]
    current_index: int


class GenerateState(ReviewState):
    questions: list[str]


class AddState(ReviewState):
    request: str


class UserStoriesState(GenerateState, AddState):
    flow: Flow
    published: dict[str, str]  # story id -> its key in Jira, set by the last step


def initial_review_state(backlog: Backlog, in_review: list[UserStory] | None = None):
    return {
        "instruction": backlog.instruction,
        "context": backlog.context,
        "existing_stories": backlog.stories,
        "in_review": in_review or [],
        "current_index": 0,
    }


def initial_generate_state(backlog: Backlog):
    return {**initial_review_state(backlog), "flow": Flow.GENERATE, "questions": []}


def initial_add_state(backlog: Backlog, request: str):
    return {**initial_review_state(backlog), "flow": Flow.ADD, "request": request}


def initial_refine_state(backlog: Backlog, story: UserStory):
    return {**initial_review_state(backlog, [story]), "flow": Flow.REFINE}
