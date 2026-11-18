from agent_flow.domain.story import ALL_REVIEWED, ANSWER_QUESTION, REFINE, REVIEW, next_story_step
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import UserStoriesState

STEP_NODES = {
    ALL_REVIEWED: "ask_missing_story",
    ANSWER_QUESTION: "answer_question",
    REFINE: "refine_story",
    REVIEW: "review_story",
}


def questions_route(state: UserStoriesState):
    if state["questions"]:
        return "ask_human"
    return "generate_stories"


def review_route(state: UserStoriesState):
    return STEP_NODES[next_story_step(state["stories"], state["current_index"])]


def missing_story_route(state: UserStoriesState):
    if state["missing_story_request"]:
        return "add_story"
    return "save_stories"
