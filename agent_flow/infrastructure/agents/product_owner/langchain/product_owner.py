"""The Product Owner as a LangChain agent.

Each task has its own agent, built once: the model reads the context with read-only tools and
answers by filling a schema (response_format). For the flow it is a black box behind the
ProductOwner port: it keeps no memory between calls and never touches the flow's state.
"""

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models import BaseChatModel

from agent_flow.application.ports import ProductOwner
from agent_flow.infrastructure.agents.product_owner.langchain import prompts
from agent_flow.infrastructure.agents.product_owner.langchain.context import PoContext
from agent_flow.infrastructure.agents.product_owner.langchain.schemas import Analysis, DraftAnswer, Generation
from agent_flow.infrastructure.agents.product_owner.langchain.tools import (
    list_approved_stories,
    list_sections,
    read_section,
)

CONTEXT_TOOLS = [list_sections, read_section]
ALL_TOOLS = [*CONTEXT_TOOLS, list_approved_stories]

# What each task gets: its system prompt, the tools it may call and the schema it must fill.
TASKS = {
    "analyze": (prompts.ANALYZE_SYSTEM, CONTEXT_TOOLS, Analysis),
    "generate": (prompts.GENERATE_SYSTEM, CONTEXT_TOOLS, Generation),
    "refine": (prompts.REFINE_SYSTEM, ALL_TOOLS, DraftAnswer),
    "add_story": (prompts.ADD_STORY_SYSTEM, ALL_TOOLS, DraftAnswer),
}

# Enough to read every section of a long document and fix a few validation errors.
MAX_MODEL_CALLS = 20


class AgentDidNotAnswer(RuntimeError):
    """The agent stopped without filling its schema."""


class LangChainProductOwner(ProductOwner):
    def __init__(self, model: BaseChatModel, max_model_calls: int = MAX_MODEL_CALLS):
        self._max_model_calls = max_model_calls
        self.agents = {
            task: self._build_agent(model, system_prompt, tools, schema)
            for task, (system_prompt, tools, schema) in TASKS.items()
        }

    def analyze_context(self, instruction, context):
        return self._ask("analyze", prompts.task_message(instruction), PoContext(context)).questions

    def generate_stories(self, instruction, context):
        generation = self._ask("generate", prompts.task_message(instruction), PoContext(context))
        return [draft.model_dump() for draft in generation.stories]

    def refine_story(self, instruction, context, story, approved, new_answers, new_feedback):
        message = prompts.refine_message(instruction, story, new_answers, new_feedback)
        return self._ask("refine", message, PoContext(context, approved)).model_dump()

    def add_story(self, instruction, context, approved, request):
        message = prompts.add_story_message(instruction, request)
        return self._ask("add_story", message, PoContext(context, approved)).model_dump()

    def _build_agent(self, model, system_prompt, tools, schema):
        return create_agent(
            model=model,
            tools=tools,
            system_prompt=system_prompt,
            # The schema becomes one more tool. A validation error goes back to the model to fix it.
            response_format=ToolStrategy(schema),
            context_schema=PoContext,
            # Stop a model that keeps calling tools without answering. Network errors and rate
            # limits are retried by the chat model itself; if they persist, they reach the flow as they are.
            middleware=[ModelCallLimitMiddleware(run_limit=self._max_model_calls)],
            # No memory: inside a flow node, do not save into the flow's checkpointer either.
            checkpointer=False,
        )

    def _ask(self, task, message, context):
        """Run the task's agent until it fills its schema, and return the validated answer."""
        result = self.agents[task].invoke({"messages": [{"role": "user", "content": message}]}, context=context)
        answer = result.get("structured_response")
        if answer is None:
            raise AgentDidNotAnswer(
                f"The Product Owner agent did not finish the '{task}' task: it answered with plain text"
                f" instead of filling the schema, or reached the limit of {self._max_model_calls} model calls."
            )
        return answer
