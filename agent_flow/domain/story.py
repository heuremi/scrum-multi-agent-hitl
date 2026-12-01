from typing import TypedDict

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"
NEEDS_HUMAN_VALIDATION = "needs_human_validation"

APPROVE_WORDS = {"aprobar", "approve"}
REJECT_WORDS = {"rechazar", "reject"}
UNKNOWN_WORDS = {"no sé", "no se", "nose", "no lo sé", "no lo se", ""}

ALL_REVIEWED = "all_reviewed"
REFINE = "refine"
REVIEW = "review"


class StoryDraft(TypedDict):
    """What the Product Owner writes for a story.

    open_questions are the questions about the story that the human did not know: the client answers them.
    """

    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[str]
    source: str
    open_questions: list[str]


class UserStory(StoryDraft):
    id: str
    status: str
    refinements: int
    feedback_history: list[str]
    tracker_key: str


def numbered(items: list[str]) -> str:
    return "\n".join(f"{number}. {item}" for number, item in enumerate(items, start=1))


def format_story(story: UserStory) -> str:
    """The story as text, for the human, the Product Owner and the story tracker."""
    lines = [
        f"[{story['id']}]",
        f"As a: {story['as_a']}",
        f"I want: {story['i_want']}",
        f"So that: {story['so_that']}",
        "",
        "Acceptance criteria:",
        numbered(story["acceptance_criteria"]),
        "",
        "Source: " + story["source"],
    ]
    if story["open_questions"]:
        lines += ["", "Pending, to resolve with the client:", numbered(story["open_questions"])]
    return "\n".join(lines)


def story_id(number: int) -> str:
    return f"US-{number}"


def next_story_number(stories: list[UserStory]) -> int:
    """The number of the next new story: stories are never deleted, so it follows the last one."""
    return len(stories) + 1


def new_story(number: int, draft: StoryDraft) -> UserStory:
    return {
        "id": story_id(number),
        **draft,
        "status": PENDING,
        "refinements": 0,
        "feedback_history": [],
        "tracker_key": "",
    }


def reopen(story: UserStory, feedback: str) -> UserStory:
    """The story ready for a new refinement round: pending again, with only this feedback to apply.

    The refinement count starts again, so the limit of refinements is per round.
    """
    return {**story, "status": PENDING, "feedback_history": [feedback], "refinements": 0}


def approved_context(existing: list[UserStory], in_review: list[UserStory]) -> list[UserStory]:
    """The approved stories the Product Owner keeps in mind: the backlog's and the ones in review.

    A backlog story that is in review counts only in its new version.
    """
    reviewing = {story["id"] for story in in_review}
    stories = [story for story in existing if story["id"] not in reviewing] + in_review
    return [story for story in stories if story["status"] == APPROVED]


def update_story(stories: list[UserStory], index: int, changes: dict) -> list[UserStory]:
    """Return a copy of stories with the story at index changed. Never modify the state in place."""
    return [{**story, **changes} if i == index else story for i, story in enumerate(stories)]


def has_new_feedback(story: UserStory) -> bool:
    return len(story["feedback_history"]) > story["refinements"]


def next_story_step(stories: list[UserStory], index: int) -> str:
    if index >= len(stories):
        return ALL_REVIEWED
    if has_new_feedback(stories[index]):
        return REFINE
    return REVIEW


def review_decision(reply: str, refinements: int, max_refinements: int) -> str | None:
    """Return the story's new status, or None when the reply is feedback to refine it."""
    word = reply.strip().lower()
    if word in APPROVE_WORDS:
        return APPROVED
    if word in REJECT_WORDS:
        return REJECTED
    if refinements >= max_refinements:
        return NEEDS_HUMAN_VALIDATION
    return None


def is_unknown_answer(reply: str) -> bool:
    return reply.strip().lower() in UNKNOWN_WORDS
