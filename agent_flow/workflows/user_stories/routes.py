from agent_flow.workflows.user_stories.state import UserStoriesState


def questions_route(state: UserStoriesState):
    if state["questions"]:
        return "ask_human"
    return "generate_stories"


def review_route(state: UserStoriesState):
    if state["current_index"] >= len(state["stories"]):
        return "ask_missing_story"
    story = state["stories"][state["current_index"]]
    if story["open_questions"]:
        return "answer_question"
    has_new_answers = len(story["answers"]) > story["applied_answers"]
    has_new_feedback = len(story["feedback_history"]) > story["refinements"]
    if has_new_answers or has_new_feedback:
        return "refine_story"
    return "review_story"


def missing_story_route(state: UserStoriesState):
    if state["missing_story_request"]:
        return "add_story"
    return "save_stories"