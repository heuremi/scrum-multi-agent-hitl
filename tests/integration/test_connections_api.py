from fastapi.testclient import TestClient

from agent_flow.application.ports import ConnectionNotConfigured
from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from tests.fakes import (
    FakeDocumentReader,
    FakeConnection,
    FakeDevelopmentWorkflow,
    FakePlanningWorkflow,
    FakeProductBacklog,
    FakeQuestionnaires,
    FakeStoryWorkflow,
)

MACHINE = "this-machine"


def run_now(job):
    job()


def build_client(*connections):
    tasks, sprints, backlogs = MemoryTaskRepository(), MemorySprintRepository(), MemoryBacklogRepository()
    return TestClient(
        create_app(
            task_development=TaskDevelopment(tasks, sprints, FakeDevelopmentWorkflow(), MemoryDevelopmentHistory(), MACHINE, run_now),
            user_stories=UserStories(backlogs, FakeStoryWorkflow(), MACHINE, run_now),
            sprint_planning=SprintPlanning(sprints, tasks, FakeProductBacklog(), backlogs, FakePlanningWorkflow(), MACHINE, run_now),
            sprint_burndown=SprintBurndown(sprints, FakePlanningWorkflow(), tasks, FakeDevelopmentWorkflow()),
            surveys=Surveys(FakeQuestionnaires(), MemorySurveyRepository(), tasks, sprints, backlogs, MACHINE),
            connections=Connections(list(connections)),
            document_reader=FakeDocumentReader(),
        )
    )


def test_the_connections_answer_200_with_the_state_of_each_one_even_when_one_fails():
    client = build_client(FakeConnection("jira", "Jira"), FakeConnection("github", "GitHub", RuntimeError("boom")))

    response = client.get("/api/connections")

    assert response.status_code == 200
    assert response.json() == [
        {"id": "jira", "name": "Jira", "state": "connected", "reason": ""},
        {"id": "github", "name": "GitHub", "state": "failed", "reason": "boom"},
    ]


def test_a_connection_without_its_settings_is_not_configured():
    client = build_client(FakeConnection("github", "GitHub", ConnectionNotConfigured("GITHUB_PAT is not set in .env.")))

    assert client.get("/api/connections").json() == [
        {"id": "github", "name": "GitHub", "state": "not_configured", "reason": "GITHUB_PAT is not set in .env."}
    ]
