"""The Product Owner as a LangChain agent.

Each task has its own agent, built once: the model reads the context with read-only tools and
answers by filling a schema (response_format). For the flow it is a black box behind the
ProductOwner port: it keeps no memory between calls and never touches the flow's state.
Only the publish task writes: it creates and updates the approved stories in Jira with its own tools.
"""

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models import BaseChatModel

from agent_flow.application.ports import ProductOwner
from agent_flow.infrastructure.agents.product_owner.langchain import prompts
from agent_flow.infrastructure.agents.product_owner.langchain.context import PoContext
from agent_flow.infrastructure.agents.product_owner.langchain.jira_tools import make_jira_tools
from agent_flow.infrastructure.agents.product_owner.langchain.schemas import (
    Analysis,
    CandidatesAnswer,
    DraftAnswer,
    Generation,
    PublishAnswer,
    SprintGoalAnswer,
)
from agent_flow.infrastructure.agents.product_owner.langchain.tools import (
    list_approved_stories,
    list_sections,
    read_section,
)
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient

CONTEXT_TOOLS = [list_sections, read_section]
ALL_TOOLS = [*CONTEXT_TOOLS, list_approved_stories]

TASKS = {
    "analyze": (prompts.ANALYZE_SYSTEM, CONTEXT_TOOLS, Analysis),
    "generate": (prompts.GENERATE_SYSTEM, CONTEXT_TOOLS, Generation),
    "refine": (prompts.REFINE_SYSTEM, ALL_TOOLS, DraftAnswer),
    "add_story": (prompts.ADD_STORY_SYSTEM, ALL_TOOLS, DraftAnswer),
    "propose_goal": (prompts.PROPOSE_GOAL_SYSTEM, [], SprintGoalAnswer),
    "propose_candidates": (prompts.PROPOSE_CANDIDATES_SYSTEM, [], CandidatesAnswer),
}

MAX_MODEL_CALLS = 10
PUBLISH_MAX_MODEL_CALLS = 40 


class AgentDidNotAnswer(RuntimeError):
    """The agent stopped without filling its schema."""


class LangChainProductOwner(ProductOwner):
    def __init__(
        self,
        model: BaseChatModel,
        max_model_calls: int = MAX_MODEL_CALLS,
        jira: JiraMcpClient | None = None,
        project_key: str = "",
    ):
        self.agents = {
            task: self._build_agent(model, system_prompt, tools, schema, max_model_calls)
            for task, (system_prompt, tools, schema) in TASKS.items()
        }
        if jira is not None:
            tools = make_jira_tools(jira, project_key)
            self.agents["publish"] = self._build_agent(
                model, prompts.PUBLISH_SYSTEM, tools, PublishAnswer, PUBLISH_MAX_MODEL_CALLS
            )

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

    def propose_goal(self, backlog, capacity, previous, feedback):
        message = prompts.propose_goal_message(backlog, capacity, previous, feedback)
        return self._ask("propose_goal", message, PoContext("")).goal

    def propose_candidates(self, backlog, goal, capacity, previous, feedback):
        message = prompts.propose_candidates_message(backlog, goal, capacity, previous, feedback)
        return self._ask("propose_candidates", message, PoContext("")).candidates

    def publish_stories(self, stories):
        if "publish" not in self.agents:
            raise RuntimeError("The Product Owner has no Jira project to publish the stories in")
        answer = self._ask("publish", prompts.publish_message(stories), PoContext(""))
        return {story.id: story.key for story in answer.stories}

    def _build_agent(self, model, system_prompt, tools, schema, max_model_calls):
        return create_agent(
            model=model,
            tools=tools,
            system_prompt=system_prompt,
            response_format=ToolStrategy(schema),
            context_schema=PoContext,
            middleware=[ModelCallLimitMiddleware(run_limit=max_model_calls)],
            checkpointer=False,
        )

    def _ask(self, task, message, context):
        """Run the task's agent until it fills its schema, and return the validated answer."""
        result = self.agents[task].invoke({"messages": [{"role": "user", "content": message}]}, context=context)
        answer = result.get("structured_response")
        if answer is None:
            raise AgentDidNotAnswer(
                f"The Product Owner agent did not finish the '{task}' task: it answered with plain text"
                " instead of filling the schema, or reached its limit of model calls."
            )
        return answer
