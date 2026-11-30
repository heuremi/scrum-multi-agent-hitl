from typing import TypedDict

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.records import story_review_record
from agent_flow.domain.story import UserStory
from agent_flow.domain.story_run import Flow
from agent_flow.infrastructure.orchestration.langgraph.records import Recorded, now


class ReviewInput(TypedDict):
    instruction: str
    context: str
    product_goal: str
    existing_stories: list[UserStory]
    in_review: list[UserStory]
    current_index: int


class GenerateInput(ReviewInput):
    questions: list[str]
    product_goal_feedback: str
    product_goal_refinements: int
    product_goal_approved: bool


class AddInput(ReviewInput):
    request: str


class ReviewState(ReviewInput, Recorded):
    pass


class GenerateState(GenerateInput, Recorded):
    pass


class AddState(AddInput, Recorded):
    pass


class UserStoriesState(GenerateState, AddState):
    flow: Flow
    published: dict[str, str]


def initial_review_state(backlog: Backlog, in_review: list[UserStory] | None = None):
    return {
        "instruction": backlog.instruction,
        "context": backlog.context,
        "product_goal": backlog.product_goal,
        "existing_stories": backlog.stories,
        "in_review": in_review or [],
        "current_index": 0,
        "records": [],
    }


def initial_generate_state(backlog: Backlog):
    """The backlog is new: the Product Owner proposes its product goal before writing the stories."""
    return {
        **initial_review_state(backlog),
        "flow": Flow.GENERATE,
        "questions": [],
        "product_goal": "",
        "product_goal_feedback": "",
        "product_goal_refinements": 0,
        "product_goal_approved": False,
    }


def initial_add_state(backlog: Backlog, request: str):
    return {**initial_review_state(backlog), "flow": Flow.ADD, "request": request}


def initial_refine_state(backlog: Backlog, story: UserStory):
    """The story comes reopened with the human's feedback: asking for the refine is the review that sends it back.

    It is the input of the user stories graph: the refine graph alone takes no records as input.
    """
    sent_back = story_review_record(story["id"], None, story["feedback_history"][-1], now())
    return {**initial_review_state(backlog, [story]), "flow": Flow.REFINE, "records": [sent_back]}
