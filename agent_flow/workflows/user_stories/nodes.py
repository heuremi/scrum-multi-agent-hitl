import re

from langgraph.types import interrupt
from pydantic import BaseModel

from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.user_stories import prompts
from agent_flow.workflows.user_stories.state import PENDING, UserStoriesState, UserStory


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
