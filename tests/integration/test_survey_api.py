import pytest
from fastapi.testclient import TestClient

from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.sprint import Sprint
from agent_flow.domain.story_run import Flow
from agent_flow.domain.task import Task
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from tests.fakes import (
    SURVEY_SCALE,
    FakeDevelopmentWorkflow,
    FakePlanningWorkflow,
    FakeProductBacklog,
    FakeQuestionnaires,
    FakeStoryWorkflow,
)

MACHINE = "this-machine"
URL = "/api/survey/development/sessions/d1"
BODY = {"moment": "end", "answers": {"useful": 4, "trust": 5, "change": "  Más contexto "}}


def run_now(job):
    job()


def build_client():
    """The API over a task SCRUM-1 with development d1, sprint 2 with planning p1 and a backlog with run r1."""
    tasks = MemoryTaskRepository()
    task = Task("SCRUM-1")
    task.start_development("d1", "m1")
    tasks.save(task)
    sprints = MemorySprintRepository()
    sprint = Sprint(2)
    sprint.start_planning("p1", "m1", capacity=20, weeks=2)
    sprints.save(sprint)
    backlogs = MemoryBacklogRepository()
    backlog = Backlog("b1", "Build a shop.", "")
    backlog.start_run("r1", Flow.GENERATE, "m1")
    backlogs.save(backlog)
    surveys = Surveys(FakeQuestionnaires(), MemorySurveyRepository(), tasks, sprints, backlogs, MACHINE)
    return TestClient(
        create_app(
            task_development=TaskDevelopment(tasks, FakeDevelopmentWorkflow(), MemoryDevelopmentHistory(), MACHINE, run_now),
            user_stories=UserStories(backlogs, FakeStoryWorkflow(), MACHINE, run_now),
            sprint_planning=SprintPlanning(sprints, FakeProductBacklog(), backlogs, FakePlanningWorkflow(), MACHINE, run_now),
            sprint_burndown=SprintBurndown(sprints, FakePlanningWorkflow(), tasks, FakeDevelopmentWorkflow()),
            surveys=surveys,
        )
    )


def test_the_questionnaire_of_a_flow():
    response = build_client().get("/api/survey/development")

    assert response.status_code == 200
    assert response.json() == {
        "flow": "development",
        "scale": list(SURVEY_SCALE),
        "questions": [
            {"id": "useful", "type": "likert", "text": "El agente me fue útil", "required": True},
            {"id": "trust", "type": "likert", "text": "Confío en el trabajo del agente", "required": True},
            {"id": "change", "type": "open", "text": "¿Qué cambiarías de la sesión?", "required": False},
        ],
    }


def test_an_unknown_flow_is_422():
    assert build_client().get("/api/survey/retro").status_code == 422


def test_answering_saves_and_returns_201():
    response = build_client().post(URL, json=BODY)

    assert response.status_code == 201
    body = response.json()
    assert body["moment"] == "end"
    assert body["answers"] == [
        {"id": "useful", "type": "likert", "text": "El agente me fue útil", "answer": 4},
        {"id": "trust", "type": "likert", "text": "Confío en el trabajo del agente", "answer": 5},
        {"id": "change", "type": "open", "text": "¿Qué cambiarías de la sesión?", "answer": "Más contexto"},
    ]
    assert body["scale"] == list(SURVEY_SCALE)
    assert "at" in body
    assert "machine" not in body
    assert "key" not in body


def test_the_responses_of_a_session():
    client = build_client()
    assert client.get(URL).json() == []

    saved = client.post(URL, json=BODY).json()

    assert client.get(URL).json() == [saved]


def test_answering_twice_at_the_same_moment_is_409():
    client = build_client()
    client.post(URL, json=BODY)

    assert client.post(URL, json=BODY).status_code == 409


@pytest.mark.parametrize("method", ["get", "post"])
def test_an_unknown_session_is_404(method):
    client = build_client()
    url = "/api/survey/sprint_planning/sessions/d1"

    response = client.get(url) if method == "get" else client.post(url, json=BODY)

    assert response.status_code == 404


@pytest.mark.parametrize(
    "answers",
    [
        {"useful": 4},
        {"useful": 6, "trust": 5},
        {"useful": "4", "trust": 5},
        {"useful": True, "trust": 5},
        {"useful": 4, "trust": 5, "extra": 3},
        {"useful": 4, "trust": 5, "change": "x" * 2001},
    ],
)
def test_invalid_answers_are_422(answers):
    response = build_client().post(URL, json={"moment": "end", "answers": answers})

    assert response.status_code == 422


def test_an_unknown_moment_is_422():
    assert build_client().post(URL, json={**BODY, "moment": "start"}).status_code == 422
