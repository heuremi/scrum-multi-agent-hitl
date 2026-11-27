from agent_flow.infrastructure.agents.developer.opencode.developer import OpenCodeDeveloper
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from agent_flow.infrastructure.backlog_repository.postgres import PostgresBacklogRepository
from agent_flow.infrastructure.chat_model.openrouter import OpenRouterChatModel, build_openrouter_model
from agent_flow.infrastructure.development_history.memory import MemoryDevelopmentHistory
from agent_flow.infrastructure.development_history.postgres import PostgresDevelopmentHistory
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.planning_workflow import LangGraphPlanningWorkflow
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.sprint_repository.memory import MemorySprintRepository
from agent_flow.infrastructure.sprint_repository.postgres import PostgresSprintRepository
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient, JiraMcpProductBacklog
from agent_flow.infrastructure.task_repository.memory import MemoryTaskRepository
from agent_flow.infrastructure.task_repository.postgres import PostgresTaskRepository
from agent_flow.infrastructure.workdir.git import GitWorkdir


def test_real_implementations_have_every_port_method():
    """A port method missing in its implementation raises TypeError when the object is created."""
    OpenCodeDeveloper("workdir", model="model")
    OpenRouterChatModel("model", api_key="key")
    jira = JiraMcpClient("https://example.atlassian.net", "email", "token")
    LangChainProductOwner(build_openrouter_model("model", api_key="key"), jira=jira, project_key="SCRUM")
    JiraMcpProductBacklog(jira, "SCRUM", "customfield_10016")
    GitWorkdir("workdir")
    LangGraphDevelopmentWorkflow(graph=None)
    LangGraphStoryWorkflow(graph=None)
    LangGraphPlanningWorkflow(graph=None)
    MemoryTaskRepository()
    PostgresTaskRepository("postgresql://unused")
    MemoryBacklogRepository()
    PostgresBacklogRepository("postgresql://unused")
    MemorySprintRepository()
    PostgresSprintRepository("postgresql://unused")
    MemoryDevelopmentHistory()
    PostgresDevelopmentHistory("postgresql://unused")
