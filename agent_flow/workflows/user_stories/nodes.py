import re
from difflib import SequenceMatcher

from langgraph.types import interrupt
from pydantic import BaseModel

from agent_flow.config import PO_MAX_REFINEMENTS
from agent_flow.shared.ports import ChatModel, StoryTracker
from agent_flow.workflows.user_stories import prompts
from agent_flow.workflows.user_stories.state import (
    APPROVED, NEEDS_HUMAN_VALIDATION, PENDING, REJECTED, COMPLETED, UserStoriesState, UserStory,
)


class Analysis(BaseModel):
    questions: list[str]


class StoryDraft(BaseModel):
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[str]
    source: str
    open_questions: list[str]


class Generation(BaseModel):
    stories: list[StoryDraft]


def parse_json(text, model_class):
    """Read the model's JSON answer."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return model_class.model_validate_json(cleaned)


def search_context(context):
    return context


def prepare_context(state: UserStoriesState):
    return {"context": search_context(state["context"])}


def make_analyze_context(model: ChatModel):
    def analyze_context(state: UserStoriesState):
        answer = model.ask(prompts.ANALYZE_SYSTEM, prompts.task_prompt(state["instruction"], state["context"]))
        analysis = parse_json(answer, Analysis)
        return {"questions": analysis.questions}

    return analyze_context


def ask_human(state: UserStoriesState):
    answers = interrupt(prompts.questions_message(state["questions"]))
    return {"context": state["context"] + prompts.answers_section(state["questions"], answers)}


def to_user_story(draft: StoryDraft, number) -> UserStory:
    return {
        "id": f"US-{number}",
        **draft.model_dump(),
        "status": PENDING,
        "refinements": 0,
        "feedback_history": [],
        "client_questions": [],
        "answers": [],
        "applied_answers": 0,
    }


def make_generate_stories(model: ChatModel):
    def generate_stories(state: UserStoriesState):
        answer = model.ask(prompts.GENERATE_SYSTEM, prompts.task_prompt(state["instruction"], state["context"]))
        generation = parse_json(answer, Generation)
        stories = [to_user_story(draft, number) for number, draft in enumerate(generation.stories, start=1)]
        return {"stories": stories}

    return generate_stories


APPROVE_WORDS = {"aprobar", "approve"}
REJECT_WORDS = {"rechazar", "reject"}


def update_story(stories, index, changes):
    """Return a copy of stories with the story at index changed. Never modify the state in place."""
    return [{**story, **changes} if i == index else story for i, story in enumerate(stories)]

UNKNOWN_WORDS = {"no sé", "no se", "nose", "no lo sé", "no lo se", ""}


def answer_question(state: UserStoriesState):
    index = state["current_index"]
    story = state["stories"][index]
    question = story["open_questions"][0]
    reply = interrupt(prompts.question_message(story, question))
    remaining = story["open_questions"][1:]

    if reply.strip().lower() in UNKNOWN_WORDS:
        changes = {"open_questions": remaining, "client_questions": story["client_questions"] + [question]}
    else:
        changes = {"open_questions": remaining, "answers": story["answers"] + [f"Q: {question}\nA: {reply}"]}

    return {"stories": update_story(state["stories"], index, changes)}

def review_story(state: UserStoriesState):
    index = state["current_index"]
    story = state["stories"][index]
    reply = interrupt(prompts.review_message(story, index + 1, len(state["stories"])))
    word = reply.strip().lower()

    if word in APPROVE_WORDS:
        changes = {"status": APPROVED}
    elif word in REJECT_WORDS:
        changes = {"status": REJECTED}
    elif story["refinements"] >= PO_MAX_REFINEMENTS:
        changes = {"status": NEEDS_HUMAN_VALIDATION, "feedback_history": story["feedback_history"] + [reply]}
    else:
        return {"stories": update_story(state["stories"], index, {"feedback_history": story["feedback_history"] + [reply]})}

    return {"stories": update_story(state["stories"], index, changes), "current_index": state["current_index"] + 1}


SIMILAR_QUESTION = 0.7


def is_client_question(question, client_questions):
    """True if the question is a pending client question, even if the model reworded it."""
    return any(
        SequenceMatcher(None, question.lower(), pending.lower()).ratio() >= SIMILAR_QUESTION
        for pending in client_questions
    )


def make_refine_story(model: ChatModel):
    def refine_story(state: UserStoriesState):
        index = state["current_index"]
        story = state["stories"][index]
        approved = [s for s in state["stories"] if s["status"] == APPROVED]
        new_answers = story["answers"][story["applied_answers"]:]
        has_new_feedback = len(story["feedback_history"]) > story["refinements"]
        new_feedback = story["feedback_history"][-1] if has_new_feedback else ""

        answer = model.ask(
            prompts.REFINE_SYSTEM,
            prompts.refine_user_prompt(state["instruction"], state["context"], story, approved, new_answers, new_feedback),
        )
        draft = parse_json(answer, StoryDraft)
        open_questions = [q for q in draft.open_questions if not is_client_question(q, story["client_questions"])]
        changes = {
            **draft.model_dump(),
            "open_questions": open_questions,
            "refinements": story["refinements"] + (1 if has_new_feedback else 0),
            "applied_answers": len(story["answers"])
        }
        return {"stories": update_story(state["stories"], index, changes)}

    return refine_story


NO_WORDS = {"no", ""}


def ask_missing_story(state: UserStoriesState):
    reply = interrupt(prompts.MISSING_STORY_MESSAGE)
    if reply.strip().lower() in NO_WORDS:
        return {"missing_story_request": ""}
    return {"missing_story_request": reply}


def make_add_story(model: ChatModel):
    def add_story(state: UserStoriesState):
        approved = [s for s in state["stories"] if s["status"] == APPROVED]
        answer = model.ask(
            prompts.ADD_STORY_SYSTEM,
            prompts.add_story_user_prompt(state["instruction"], state["context"], approved, state["missing_story_request"]),
        )
        draft = parse_json(answer, StoryDraft)
        story = to_user_story(draft, len(state["stories"]) + 1)
        return {"stories": state["stories"] + [story], "missing_story_request": ""}

    return add_story


def make_save_stories(tracker: StoryTracker):
    def save_stories(state: UserStoriesState):
        lines = []
        for story in state["stories"]:
            if story["status"] == APPROVED:
                key = tracker.create_story(story["i_want"], prompts.format_story(story))
                lines.append(f"{story['id']}: saved as {key}")
            else:
                lines.append(f"{story['id']}: {story['status']} (not saved)")
        return {"outcome": COMPLETED, "summary": "\n".join(lines)}

    return save_stories