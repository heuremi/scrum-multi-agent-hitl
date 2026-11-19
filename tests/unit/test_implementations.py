from agent_flow.infrastructure.agents.developer.opencode.developer import OpenCodeDeveloper
from agent_flow.infrastructure.agents.product_owner.llm.product_owner import LlmProductOwner
from agent_flow.infrastructure.chat_model.openrouter import OpenRouterChatModel
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.session_service import LangGraphSessionService
from agent_flow.infrastructure.story_tracker.mock_jira import MockJiraStoryTracker
from agent_flow.infrastructure.task_repository.memory import MemoryTaskRepository
from agent_flow.infrastructure.task_repository.postgres import PostgresTaskRepository
from agent_flow.infrastructure.workdir.git import GitWorkdir


def test_real_implementations_have_every_port_method():
    """A port method missing in its implementation raises TypeError when the object is created."""
    OpenCodeDeveloper("workdir", model="model")
    OpenRouterChatModel("model", api_key="key")
    LlmProductOwner(OpenRouterChatModel("model", api_key="key"))
    MockJiraStoryTracker("stories.json")
    GitWorkdir("workdir")
    LangGraphSessionService(graph=None, initial_state=None)
    LangGraphDevelopmentWorkflow(graph=None)
    MemoryTaskRepository()
    PostgresTaskRepository("postgresql://unused")
