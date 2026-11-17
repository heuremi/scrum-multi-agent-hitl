import re

from langgraph.types import interrupt
from pydantic import BaseModel

from agent_flow.config import PO_MAX_REFINEMENTS
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.user_stories import prompts
from agent_flow.workflows.user_stories.state import (
    APPROVED, NEEDS_HUMAN_VALIDATION, PENDING, REJECTED, UserStoriesState, UserStory,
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


def make_refine_story(model: ChatModel):
    def refine_story(state: UserStoriesState):
        index = state["current_index"]
        story = state["stories"][index]
        approved = [s for s in state["stories"] if s["status"] == APPROVED]
        answer = model.ask(
            prompts.REFINE_SYSTEM,
            prompts.refine_user_prompt(state["instruction"], state["context"], story, approved),
        )
        draft = parse_json(answer, StoryDraft)
        changes = {**draft.model_dump(), "refinements": story["refinements"] + 1}
        return {"stories": update_story(state["stories"], index, changes)}

    return refine_story