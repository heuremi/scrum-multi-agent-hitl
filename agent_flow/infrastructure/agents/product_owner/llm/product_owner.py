import re

from pydantic import BaseModel

from agent_flow.application.ports import ChatModel, ProductOwner
from agent_flow.infrastructure.agents.product_owner.llm import prompts


class Analysis(BaseModel):
    questions: list[str]


class DraftAnswer(BaseModel):
    as_a: str
    i_want: str
    so_that: str
    acceptance_criteria: list[str]
    source: str
    open_questions: list[str]


class Generation(BaseModel):
    stories: list[DraftAnswer]


def parse_json(text, model_class):
    """Read the model's JSON answer."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return model_class.model_validate_json(cleaned)


class LlmProductOwner(ProductOwner):
    def __init__(self, model: ChatModel):
        self.model = model

    def analyze_context(self, instruction, context):
        answer = self.model.ask(prompts.ANALYZE_SYSTEM, prompts.task_prompt(instruction, context))
        return parse_json(answer, Analysis).questions

    def generate_stories(self, instruction, context):
        answer = self.model.ask(prompts.GENERATE_SYSTEM, prompts.task_prompt(instruction, context))
        return [draft.model_dump() for draft in parse_json(answer, Generation).stories]

    def refine_story(self, instruction, context, story, approved, new_answers, new_feedback):
        user = prompts.refine_user_prompt(instruction, context, story, approved, new_answers, new_feedback)
        return parse_json(self.model.ask(prompts.REFINE_SYSTEM, user), DraftAnswer).model_dump()

    def add_story(self, instruction, context, approved, request):
        user = prompts.add_story_user_prompt(instruction, context, approved, request)
        return parse_json(self.model.ask(prompts.ADD_STORY_SYSTEM, user), DraftAnswer).model_dump()
