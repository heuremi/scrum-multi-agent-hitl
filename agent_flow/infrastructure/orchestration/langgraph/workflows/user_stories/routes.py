from langgraph.graph import END

from agent_flow.domain.story import ALL_REVIEWED, ANSWER_QUESTION, REFINE, REVIEW, next_story_step
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import (
    GenerateState,
    ReviewState,
    UserStoriesState,
)

STEP_NODES = {
    ALL_REVIEWED: END,
    ANSWER_QUESTION: "answer_question",
    REFINE: "refine_story",
    REVIEW: "review_story",
}


def questions_route(state: GenerateState):
    if state["questions"]:
        return "ask_human"
    return "propose_product_goal"


def product_goal_route(state: GenerateState):
    if state["product_goal_approved"]:
        return "generate_stories"
    return "propose_product_goal"


def review_route(state: ReviewState):
    return STEP_NODES[next_story_step(state["in_review"], state["current_index"])]


def flow_route(state: UserStoriesState):
    return state["flow"]
