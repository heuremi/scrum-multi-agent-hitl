from agent_flow.infrastructure.agents.developer.opencode.developer import OpenCodeDeveloper
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import LangChainProductOwner
from agent_flow.infrastructure.chat_model.zai import ZaiChatModel, build_zai_model
from agent_flow.infrastructure.code_host.github_mcp import GithubMcpPullRequests
from agent_flow.infrastructure.orchestration.langgraph.development_workflow import LangGraphDevelopmentWorkflow
from agent_flow.infrastructure.orchestration.langgraph.planning_workflow import LangGraphPlanningWorkflow
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.infrastructure.repository.postgres.backlog import PostgresBacklogRepository
from agent_flow.infrastructure.repository.postgres.development_history import PostgresDevelopmentHistory
from agent_flow.infrastructure.repository.postgres.sprint import PostgresSprintRepository
from agent_flow.infrastructure.repository.postgres.survey import PostgresSurveyRepository
from agent_flow.infrastructure.repository.postgres.task import PostgresTaskRepository
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient, JiraMcpProductBacklog, JiraMcpTaskTracker
from agent_flow.infrastructure.survey.json_questionnaires import JsonQuestionnaires
from agent_flow.infrastructure.workdir.git import GitWorkdir


def test_real_implementations_have_every_port_method():
    """A port method missing in its implementation raises TypeError when the object is created."""
    OpenCodeDeveloper("workdir", model="model")
    ZaiChatModel("model", api_key="key")
    jira = JiraMcpClient("https://example.atlassian.net", "token")
    LangChainProductOwner(build_zai_model("model", api_key="key"), max_questions=10, jira=jira, project_key="SCRUM")
    JiraMcpProductBacklog(jira, "SCRUM", "customfield_10016")
    JiraMcpTaskTracker(jira)
    GitWorkdir("workdir")
    GithubMcpPullRequests("token")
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
    JsonQuestionnaires()
    MemorySurveyRepository()
    PostgresSurveyRepository("postgresql://unused")
