from typing import TypedDict

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"
NEEDS_HUMAN_VALIDATION = "needs_human_validation"

COMPLETED = "completed"


class UserStory(TypedDict):
    id: str
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[str]
    source: str
    open_questions: list[str]
    status: str
    refinements: int
    feedback_history: list[str]
    client_questions: list[str]
    answers: list[str]
    applied_answers: int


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