import pytest
from fastapi.testclient import TestClient

from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.definition_of_done import load_definition_of_done
from agent_flow.domain.development import Stage
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from tests.fakes import (
    PULL_REQUEST,
    FakeDevelopmentWorkflow,
    FakeDocumentReader,
    FakePlanningWorkflow,
    FakeProductBacklog,
    FakeQuestionnaires,
    FakeStoryWorkflow,
    finished,
    planned_sprints,
    waiting,
)

MACHINE = "this-machine"
DEVELOPMENT = "/api/tasks/SCRUM-1/development"
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}


def run_now(job):
    job()


def build_client(*results, tasks=None, stages=(), records=({"kind": "agent_run"},), pull_requests=(), sprints=None):
    workflow = FakeDevelopmentWorkflow(results, records=records, stages=stages, pull_requests=pull_requests)
    sprints = sprints if sprints is not None else planned_sprints("SCRUM-1", "SCRUM-2")
    service = TaskDevelopment(tasks or MemoryTaskRepository(), sprints, workflow, MemoryDevelopmentHistory(), MACHINE, run_now)
    user_stories = UserStories(MemoryBacklogRepository(), FakeStoryWorkflow(), MACHINE, run_now)
    sprint_planning = SprintPlanning(
        MemorySprintRepository(), MemoryTaskRepository(), FakeProductBacklog(), MemoryBacklogRepository(), FakePlanningWorkflow(), MACHINE, run_now
    )
    sprint_burndown = SprintBurndown(MemorySprintRepository(), FakePlanningWorkflow(), MemoryTaskRepository(), FakeDevelopmentWorkflow())
    surveys = Surveys(FakeQuestionnaires(), MemorySurveyRepository(), MemoryTaskRepository(), MemorySprintRepository(), MemoryBacklogRepository(), MACHINE)
    return TestClient(
        create_app(
            task_development=service,
            user_stories=user_stories,
            sprint_planning=sprint_planning,
            sprint_burndown=sprint_burndown,
            surveys=surveys,
            connections=Connections([]),
            document_reader=FakeDocumentReader(),
        )
    )


def test_start_answers_202_and_the_step_runs_in_the_background():
    client = build_client(waiting("Is the branch OK?"), stages=[Stage.PREPARE_REPO])

    response = client.post(DEVELOPMENT)

    assert response.status_code == 202
    assert response.json()["status"] == "running"
    assert response.json()["mine"] is True
    current = client.get(DEVELOPMENT).json()
    assert current["status"] == "waiting"
    assert current["stage"] == "prepare_repo"
    assert current["question"] == "Is the branch OK?"


def test_answer_until_the_development_finishes():
    client = build_client(waiting(), finished("completed", "Committed."))
    client.post(DEVELOPMENT)

    response = client.post(f"{DEVELOPMENT}/answer", json={"answer": "yes"})

    assert response.status_code == 202
    current = client.get(DEVELOPMENT).json()
    assert current["status"] == "finished"
    assert current["outcome"] == "completed"
    assert client.get(f"{DEVELOPMENT}/records").json() == [{"kind": "agent_run"}]


def test_the_development_gives_the_address_of_its_pull_request():
    client = build_client(waiting("Reply when it is reviewed."), pull_requests=[PULL_REQUEST])

    client.post(DEVELOPMENT)

    assert client.get(DEVELOPMENT).json()["pull_request"] == PULL_REQUEST


def test_metrics_of_a_task_and_of_all():
    plan_run = {"kind": "agent_run", "duration_s": 2.0, "usage": {"input_tokens": 10, "output_tokens": 5}, "questions": []}
    client = build_client(finished(), records=[plan_run, {"kind": "human_review", "stage": "plan", "approved": False}])
    client.post(DEVELOPMENT)

    metrics = client.get("/api/tasks/SCRUM-1/metrics").json()
    summary = client.get("/api/tasks/metrics").json()

    assert metrics["developments"] == 1
    assert metrics["total_tokens"] == 15
    assert metrics["plan_approved"] is False
    assert metrics["code_approved"] is None
    assert summary == {
        "tasks": 1,
        "developments": 1,
        "plans_reviewed": 1,
        "unapproved_plan_rate": 1.0,
        "code_reviewed": 0,
        "code_acceptance_rate": None,
        "tokens": {
            "input_tokens": 10,
            "output_tokens": 5,
            "reasoning_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        "total_tokens": 15,
        "duration_s": 2.0,
        "human_clarifications": 0,
    }


def test_retry_and_abandon():
    client = build_client(RuntimeError("OpenCode crashed"), waiting())
    client.post(DEVELOPMENT)
    assert client.get(DEVELOPMENT).json()["status"] == "stopped"

    assert client.post(f"{DEVELOPMENT}/retry").status_code == 202
    assert client.get(DEVELOPMENT).json()["status"] == "waiting"

    response = client.post(f"{DEVELOPMENT}/abandon")
    assert response.status_code == 200
    assert response.json()["status"] == "abandoned"


def test_list_tasks():
    client = build_client(waiting())
    client.post("/api/tasks/scrum-1/development")

    tasks = client.get("/api/tasks").json()

    assert [(task["key"], task["done"], task["development"]["status"]) for task in tasks] == [("SCRUM-1", False, "waiting")]


def test_development_of_another_machine_is_read_only():
    tasks = MemoryTaskRepository()
    other = TaskDevelopment(
        tasks, planned_sprints("SCRUM-1"), FakeDevelopmentWorkflow([waiting()]), MemoryDevelopmentHistory(), "other-machine", run_now
    )
    other.start("SCRUM-1")
    client = build_client(tasks=tasks)

    assert client.get(DEVELOPMENT).json()["mine"] is False
    assert client.post(f"{DEVELOPMENT}/answer", json={"answer": "yes"}).status_code == 403
    assert client.post(f"{DEVELOPMENT}/abandon").status_code == 403


@pytest.mark.parametrize(
    "method, path, body, status_code",
    [
        ("post", "/api/tasks/not-a-key/development", None, 422),
        ("get", "/api/tasks/SCRUM-2/development", None, 404),
        ("post", DEVELOPMENT, None, 409),  # already in progress
        ("post", "/api/tasks/SCRUM-2/development", None, 409),  # this machine is busy
        ("post", f"{DEVELOPMENT}/retry", None, 409),  # not stopped
        ("get", f"{DEVELOPMENT}/records", None, 409),  # not finished
        ("get", "/api/tasks/SCRUM-1/metrics", None, 409),  # no finished development
        ("post", f"{DEVELOPMENT}/answer", {}, 422),  # no answer in the body
    ],
)
def test_errors(method, path, body, status_code):
    client = build_client(waiting())
    client.post(DEVELOPMENT)

    response = client.request(method, path, json=body)

    assert response.status_code == status_code
    assert "detail" in response.json()


def test_project_routes_are_still_a_skeleton():
    client = build_client()

    assert client.get("/api/project").status_code == 501
    assert client.post("/api/project/advance").status_code == 501


def test_the_definition_of_done_is_the_markdown_of_its_file():
    response = build_client().get("/api/definition-of-done")

    assert response.status_code == 200
    assert response.json() == {"markdown": load_definition_of_done()}
    assert response.json()["markdown"].startswith("# Definition of Done")


def test_openapi_describes_the_contract():
    paths = build_client().get("/openapi.json").json()["paths"]

    assert "/api/tasks/{key}/development/answer" in paths
    assert "/api/tasks/{key}/metrics" in paths
    assert "/api/tasks/{key}/development/metrics" not in paths
    assert "/api/sessions" not in paths


def test_questions_with_options_are_answered_with_one_answer_each():
    client = build_client(waiting("The Developer needs your answers to go on.", [LANGUAGE]), finished())
    client.post(DEVELOPMENT)
    assert client.get(DEVELOPMENT).json()["questions"] == [LANGUAGE]
    response = client.post(f"{DEVELOPMENT}/answer", json={"answers": [PYTHON]})
    assert response.status_code == 202


def test_a_text_answer_to_questions_with_options_is_422_and_the_development_keeps_waiting():
    client = build_client(waiting("The Developer needs your answers to go on.", [LANGUAGE]))
    client.post(DEVELOPMENT)
    assert client.post(f"{DEVELOPMENT}/answer", json={"answer": "Python"}).status_code == 422
    assert client.get(DEVELOPMENT).json()["status"] == "waiting"


def test_start_without_a_planned_sprint_answers_409():
    client = build_client(waiting(), sprints=MemorySprintRepository())

    response = client.post(DEVELOPMENT)

    assert response.status_code == 409
    assert response.json()["detail"] == "No sprint has been planned: plan a sprint before developing its tasks"
    assert client.get("/api/tasks").json() == []


def test_start_of_a_task_outside_the_sprint_answers_409():
    response = build_client(waiting(), sprints=planned_sprints("SCRUM-2")).post(DEVELOPMENT)

    assert response.status_code == 409
    assert response.json()["detail"] == "SCRUM-1 is not a task of sprint 1"


def test_the_sprint_in_progress_lists_its_tasks():
    body = build_client(sprints=planned_sprints("SCRUM-1", "SCRUM-2")).get("/api/tasks/sprint").json()

    assert body == {"number": 1, "tasks": ["SCRUM-1", "SCRUM-2"]}


def test_before_the_first_planning_there_is_no_sprint_in_progress():
    response = build_client(sprints=MemorySprintRepository()).get("/api/tasks/sprint")

    assert response.status_code == 200
    assert response.json() == {"number": None, "tasks": []}
