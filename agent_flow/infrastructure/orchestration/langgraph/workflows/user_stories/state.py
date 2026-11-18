from typing import TypedDict

from agent_flow.domain.story import UserStory


class UserStoriesState(TypedDict):
    instruction: str
    context: str
    questions: list[str]
    stories: list[UserStory]
    current_index: int
    missing_story_request: str
    outcome: str
    summary: str


def initial_user_stories_state(instruction, context):
    return {
        "instruction": instruction,
        "context": context,
        "questions": [],
        "stories": [],
        "current_index": 0,
        "missing_story_request": "",
        "outcome": "",
        "summary": "",
    }
