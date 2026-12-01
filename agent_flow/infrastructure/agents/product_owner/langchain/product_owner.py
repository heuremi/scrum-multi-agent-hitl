"""The Product Owner as a LangChain agent.

Each task has its own agent, built once: the model reads the context with read-only tools and
answers by filling a schema (response_format). For the flow it is a black box behind the
ProductOwner port: it keeps no memory between calls and never changes the flow's state.
Only the publish task writes: it creates and updates the approved stories in Jira with its own tools.
The tasks that analyze the context and write stories can ask the human with ask_human: the run pauses
until the human answers, so their agents save their steps in the checkpointer of the flow that runs
them (checkpointer=None), only to resume from them.

A failed step must not be saved, or a retry would resume after it: so a model that answers with plain
text, or a run past its limit of model calls, raises inside the model call, and the retry calls the
model again. The limit counts the model calls of each stretch: until the human answers, or until a retry.
"""

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage

from agent_flow.application.ports import AskHuman, ProductOwner
from agent_flow.domain.agent_run import AgentResult, Usage
from agent_flow.infrastructure.agents.product_owner.langchain import prompts
from agent_flow.infrastructure.agents.product_owner.langchain.context import PoContext
from agent_flow.infrastructure.agents.product_owner.langchain.human_tools import make_ask_human, read_asked
from agent_flow.infrastructure.agents.product_owner.langchain.jira_tools import make_jira_tools
from agent_flow.infrastructure.agents.product_owner.langchain.schemas import (
    Analysis,
    CandidatesAnswer,
    DraftAnswer,
    Generation,
    ProductGoalAnswer,
    PublishAnswer,
    SprintGoalAnswer,
)
from agent_flow.infrastructure.agents.product_owner.langchain.timing import Timing, read_time
from agent_flow.infrastructure.agents.product_owner.langchain.tools import (
    list_approved_stories,
    list_sections,
    read_section,
)
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient

CONTEXT_TOOLS = [list_sections, read_section]
ALL_TOOLS = [*CONTEXT_TOOLS, list_approved_stories]

TASKS = {
    "propose_product_goal": (prompts.PROPOSE_PRODUCT_GOAL_SYSTEM, CONTEXT_TOOLS, ProductGoalAnswer),
    "propose_goal": (prompts.PROPOSE_GOAL_SYSTEM, [], SprintGoalAnswer),
    "propose_candidates": (prompts.PROPOSE_CANDIDATES_SYSTEM, [], CandidatesAnswer),
}

ASKING_TASKS = {
    "analyze": (prompts.analyze_system, CONTEXT_TOOLS, Analysis),
    "generate": (prompts.generate_system, CONTEXT_TOOLS, Generation),
    "refine": (prompts.refine_system, ALL_TOOLS, DraftAnswer),
    "add_story": (prompts.add_story_system, ALL_TOOLS, DraftAnswer),
}

MAX_MODEL_CALLS = 20
PUBLISH_MAX_MODEL_CALLS = 40


class AgentDidNotAnswer(RuntimeError):
    """The agent stopped without filling its schema."""


class MustAnswer(AgentMiddleware):
    """Keeps the agent working until it fills its schema.

    A model that answers with plain text raises. A schema that failed validation is marked as an error: LangChain
    leaves it as a success, and when the same turn also called other tools it ends the run without an answer.
    """

    def wrap_model_call(self, request, handler):
        response = handler(request)
        if response.structured_response is not None:
            return response
        for message in response.result:
            if isinstance(message, ToolMessage):
                message.status = "error"
        if not any(isinstance(message, AIMessage) and message.tool_calls for message in response.result):
            raise AgentDidNotAnswer("The Product Owner agent answered with plain text instead of filling the schema.")
        return response


class LangChainProductOwner(ProductOwner):
    def __init__(
        self,
        model: BaseChatModel,
        max_model_calls: int = MAX_MODEL_CALLS,
        *,
        max_questions: int,
        ask: AskHuman | None = None,
        jira: JiraMcpClient | None = None,
        project_key: str = "",
    ):
        self.agents = {
            task: self._build_agent(model, system_prompt, tools, schema, max_model_calls)
            for task, (system_prompt, tools, schema) in TASKS.items()
        }
        if ask is not None:
            ask_human = make_ask_human(ask, max_questions)
            for task, (system_prompt, tools, schema) in ASKING_TASKS.items():
                self.agents[task] = self._build_agent(
                    model, system_prompt(max_questions), [*tools, ask_human], schema, max_model_calls, pauses=True
                )
        if jira is not None:
            tools = make_jira_tools(jira, project_key)
            self.agents["publish"] = self._build_agent(
                model, prompts.PUBLISH_SYSTEM, tools, PublishAnswer, PUBLISH_MAX_MODEL_CALLS
            )

    def analyze_context(self, instruction, context):
        message = prompts.task_message(instruction)
        return self._ask("analyze", message, PoContext(context), lambda _: None)

    def propose_product_goal(self, instruction, context, previous, feedback):
        message = prompts.propose_product_goal_message(instruction, previous, feedback)
        return self._ask("propose_product_goal", message, PoContext(context), lambda answer: answer.goal)

    def generate_stories(self, instruction, context, product_goal):
        message = prompts.task_message(instruction, product_goal)
        return self._ask(
            "generate", message, PoContext(context), lambda generation: [d.model_dump() for d in generation.stories]
        )

    def refine_story(self, instruction, context, product_goal, story, approved, new_feedback):
        message = prompts.refine_message(instruction, product_goal, story, new_feedback)
        return self._ask("refine", message, PoContext(context, approved), lambda draft: draft.model_dump())

    def add_story(self, instruction, context, product_goal, approved, request):
        message = prompts.add_story_message(instruction, product_goal, request)
        return self._ask("add_story", message, PoContext(context, approved), lambda draft: draft.model_dump())

    def propose_goal(self, backlog, capacity, product_goal, previous, feedback):
        message = prompts.propose_goal_message(backlog, capacity, product_goal, previous, feedback)
        return self._ask("propose_goal", message, PoContext(""), lambda answer: answer.goal)

    def propose_candidates(self, backlog, goal, capacity, previous, feedback):
        message = prompts.propose_candidates_message(backlog, goal, capacity, previous, feedback)
        return self._ask("propose_candidates", message, PoContext(""), lambda answer: answer.candidates)

    def publish_stories(self, stories):
        if "publish" not in self.agents:
            raise RuntimeError("The Product Owner has no Jira project to publish the stories in")
        message = prompts.publish_message(stories)
        return self._ask(
            "publish", message, PoContext(""), lambda answer: {story.id: story.key for story in answer.stories}
        )

    def _build_agent(self, model, system_prompt, tools, schema, max_model_calls, pauses=False):
        """An agent that pauses to ask the human keeps its steps in the checkpointer of the flow, to resume from them."""
        return create_agent(
            model=model,
            tools=tools,
            system_prompt=system_prompt,
            response_format=ToolStrategy(schema),
            context_schema=PoContext,
            middleware=[
                Timing(),
                MustAnswer(),
                ModelCallLimitMiddleware(run_limit=max_model_calls, exit_behavior="error"),
            ],
            checkpointer=None if pauses else False,
        )

    def _ask(self, task, message, context, read):
        """Run the task's agent until it fills its schema; the output is what read takes from the validated answer."""
        if task not in self.agents:
            raise RuntimeError(f"The Product Owner cannot do the '{task}' task: it was built without a way to ask the human")
        try:
            result = self.agents[task].invoke({"messages": [{"role": "user", "content": message}]}, context=context)
        except ModelCallLimitExceededError as error:
            raise AgentDidNotAnswer(
                f"The Product Owner agent did not finish the '{task}' task: it reached its limit of model calls."
            ) from error
        answer = result.get("structured_response")
        if answer is None:
            raise AgentDidNotAnswer(f"The Product Owner agent ended the '{task}' task without filling its schema.")
        messages = result["messages"]
        model, usage = read_usage(messages)
        started_at, duration_s = read_time(messages)
        return AgentResult(
            success=True,
            output=read(answer),
            model=model,
            usage=usage,
            asked=read_asked(messages),
            started_at=started_at,
            duration_s=duration_s,
        )


def read_usage(messages) -> tuple[str | None, Usage | None]:
    """The model that answered and the tokens of all its calls in the run (None if the model reported none)."""
    model, usage = None, None
    for message in messages:
        if not isinstance(message, AIMessage):
            continue
        model = message.response_metadata.get("model_name") or model
        if message.usage_metadata:
            usage = add_tokens(usage, message.usage_metadata)
    return model, usage


def add_tokens(usage, tokens):
    """Add the tokens of one model call to the run's total, counting each token once, as the Developer does.

    LangChain counts the cache tokens in the input and the reasoning tokens in the output, so they are taken out,
    never below 0, in case a provider reports them some other way.
    """
    usage = usage or {
        "input_tokens": 0,
        "output_tokens": 0,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }
    input_details = tokens.get("input_token_details") or {}
    cache_read = input_details.get("cache_read") or 0
    cache_write = input_details.get("cache_creation") or 0
    reasoning = (tokens.get("output_token_details") or {}).get("reasoning") or 0
    return {
        "input_tokens": usage["input_tokens"] + max(0, tokens["input_tokens"] - cache_read - cache_write),
        "output_tokens": usage["output_tokens"] + max(0, tokens["output_tokens"] - reasoning),
        "reasoning_tokens": usage["reasoning_tokens"] + reasoning,
        "cache_read_tokens": usage["cache_read_tokens"] + cache_read,
        "cache_write_tokens": usage["cache_write_tokens"] + cache_write,
    }
