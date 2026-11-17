from langgraph.graph import END

from agent_flow.workflows.user_stories.state import UserStoriesState


def questions_route(state: UserStoriesState):
    if state["questions"]:
        return "ask_human"
    return "generate_stories"


def review_route(state: UserStoriesState):
    if state["current_index"] >= len(state["stories"]):
        return END
    story = state["stories"][state["current_index"]]
    if len(story["feedback_history"]) > story["refinements"]:
        return "refine_story"
    return "review_story"