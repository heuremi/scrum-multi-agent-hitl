from langgraph.graph import END

from agent_flow.workflows.user_stories.state import UserStoriesState


def questions_route(state: UserStoriesState):
    if state["questions"]:
        return "ask_human"
    return END