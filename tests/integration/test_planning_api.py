from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from agent_flow.application.ports import ProductBacklog, PublishedSprint, StoryTrackerError
from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.outcomes import PLANNING_LIMIT_REACHED
from agent_flow.domain.task import Task
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from tests.fakes import (
    FakeDocumentReader,
    FakeDevelopmentWorkflow,
    FakePlanningWorkflow,
    FakeProductBacklog,
    FakeQuestionnaires,
    FakeStoryWorkflow,
    backlogs_after_kickoff,
    done_tasks,
    finished,
    waiting,
)

MACHINE = "this-machine"
START = {"capacity": 20, "weeks": 2}
BACKLOG = [
    {"key": "SCRUM-1", "summary": "Log in", "description": "", "story_points": None},
    {"key": "SCRUM-2", "summary": "Log out", "description": "", "story_points": None},
]

PUBLISHED = PublishedSprint(
    sprint_id="42",
    sprint_backlog={"SCRUM-1": ["TASK-1", "TASK-2"], "SCRUM-2": ["TASK-3"]},
    start=date(2026, 12, 2),
    end=date(2026, 12, 9),
)
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = "The Developer needs your answers to estimate the candidate stories."
GOAL_APPROVED = [
    {"kind": "agent_proposal", "at": "2026-12-02T10:00:00+00:00", "agent": "product_owner", "step": "goal", "round": 1,
     "story": None, "proposal": {"goal": "Log in"}, "problems": []},
    {"kind": "human_review", "at": "2026-12-02T10:01:00+00:00", "stage": "goal", "approved": True, "feedback": ""},
]
TODAY = date(2026, 12, 4)


def tasks_approved(story, hours):
    drafts = [{"summary": "A task", "description": "", "acceptance_criteria": ["Works"], "hours": value} for value in hours]
    return [
        {"kind": "agent_proposal", "at": "2026-12-02T10:02:00+00:00", "agent": "developer", "step": "tasks", "round": 1,
         "story": story, "proposal": {"tasks": drafts}, "problems": []},
        {"kind": "human_review", "at": "2026-12-02T10:03:00+00:00", "stage": "tasks", "approved": True, "feedback": ""},
    ]


SPRINT_PUBLISHED = [
    *tasks_approved("SCRUM-1", [4, 5]),
    *tasks_approved("SCRUM-2", [2.5]),
    {"kind": "agent_proposal", "at": "2026-12-02T10:04:00+00:00", "agent": "developer", "step": "publish", "round": 1,
     "story": None, "proposal": {"sprint_id": "42", "stories": PUBLISHED.sprint_backlog}, "problems": []},
]


class UnreachableJira(ProductBacklog):
    def items(self):
        raise StoryTrackerError("Could not reach Jira through the MCP server")


def run_now(job):
    job()


def build_client(
    *results,
    sprints=None,
    backlog=None,
    machine=MACHINE,
    run_in_background=run_now,
    records=({"kind": "agent_proposal"},),
    tasks=None,
    development_records=None,
    backlogs=None,
):
    workflow = FakePlanningWorkflow(results, published=PUBLISHED, records=records)
    backlog = FakeProductBacklog(BACKLOG) if backlog is None else backlog
    sprints = sprints or MemorySprintRepository()
    tasks = tasks or MemoryTaskRepository()
    development_workflow = FakeDevelopmentWorkflow(records_by_development=development_records)
    backlogs = backlogs or backlogs_after_kickoff()
    sprint_planning = SprintPlanning(sprints, tasks, backlog, backlogs, workflow, machine, run_in_background)
    task_development = TaskDevelopment(tasks, sprints, development_workflow, MemoryDevelopmentHistory(), machine, run_now)
    user_stories = UserStories(MemoryBacklogRepository(), FakeStoryWorkflow(), machine, run_now)
    sprint_burndown = SprintBurndown(sprints, workflow, tasks, development_workflow, today=lambda: TODAY)
    surveys = Surveys(FakeQuestionnaires(), MemorySurveyRepository(), MemoryTaskRepository(), MemorySprintRepository(), MemoryBacklogRepository(), machine)
    return TestClient(
        create_app(
            task_development=task_development,
            user_stories=user_stories,
            sprint_planning=sprint_planning,
            sprint_burndown=sprint_burndown,
            surveys=surveys,
            connections=Connections([]),
            document_reader=FakeDocumentReader(),
        )
    )


def test_start_answers_202_and_the_step_runs_in_the_background():
    client = build_client(waiting("Is the goal OK?"))

    response = client.post("/api/sprint/planning", json=START)

    assert response.status_code == 202
    assert (response.json()["sprint_number"], response.json()["status"], response.json()["mine"]) == (1, "running", True)
    planning = client.get("/api/sprint/planning").json()
    assert (planning["status"], planning["question"]) == ("waiting", "Is the goal OK?")


def test_answer_until_the_developer_publishes_the_sprint():
    client = build_client(waiting(), finished("completed", "Published as sprint 42."))
    client.post("/api/sprint/planning", json=START)

    assert client.post("/api/sprint/planning/answer", json={"answer": "aprobar"}).status_code == 202

    sprint = client.get("/api/sprint").json()
    assert (sprint["planning"]["status"], sprint["planning"]["outcome"]) == ("finished", "completed")
    assert (sprint["number"], sprint["tracker_id"], sprint["sprint_backlog"]) == (1, "42", PUBLISHED.sprint_backlog)


def test_a_failed_step_stops_and_retry_goes_on():
    client = build_client(RuntimeError("OpenCode crashed"), waiting())
    client.post("/api/sprint/planning", json=START)
    assert client.get("/api/sprint/planning").json()["status"] == "stopped"

    assert client.post("/api/sprint/planning/retry").status_code == 202
    assert client.get("/api/sprint/planning").json()["status"] == "waiting"


def test_a_planning_that_could_not_publish_leaves_the_sprint_unlinked():
    client = build_client(finished(PLANNING_LIMIT_REACHED, "Check Jira."), waiting())
    client.post("/api/sprint/planning", json=START)

    sprint = client.get("/api/sprint").json()
    assert (sprint["planning"]["outcome"], sprint["tracker_id"], sprint["sprint_backlog"]) == (
        PLANNING_LIMIT_REACHED,
        None,
        {},
    )
    again = client.post("/api/sprint/planning", json=START)
    assert (again.status_code, again.json()["sprint_number"]) == (202, 1)


def test_abandon_frees_the_sprint_for_another_planning():
    client = build_client(waiting(), waiting())
    client.post("/api/sprint/planning", json=START)

    response = client.post("/api/sprint/planning/abandon")

    assert (response.status_code, response.json()["status"]) == (200, "abandoned")
    again = client.post("/api/sprint/planning", json=START)
    assert (again.status_code, again.json()["sprint_number"]) == (202, 1)


def test_records_of_the_last_finished_planning():
    client = build_client(finished())
    client.post("/api/sprint/planning", json=START)

    assert client.get("/api/sprint/planning/records").json() == [{"kind": "agent_proposal"}]
    assert client.get("/api/sprint/planning/records", params={"sprint": 1}).status_code == 200
    assert client.get("/api/sprint/planning/records", params={"sprint": 9}).status_code == 404


def test_metrics_of_the_last_finished_planning():
    client = build_client(finished(), records=GOAL_APPROVED)
    client.post("/api/sprint/planning", json=START)

    metrics = client.get("/api/sprint/planning/metrics").json()

    assert (metrics["sprint_goal_approved"], metrics["developer"]["total_tokens"], metrics["estimates"]) == (True, 0, [])
    assert client.get("/api/sprint/planning/metrics", params={"sprint": 9}).status_code == 404


def test_burndown_of_the_published_sprint():
    tasks = MemoryTaskRepository()
    task = Task("TASK-1")
    task.start_development("d1", MACHINE).finish("completed", "Committed.")
    tasks.save(task)
    code_approved = {"kind": "human_review", "at": datetime(2026, 12, 3, 12).astimezone().isoformat(), "stage": "code",
                     "approved": True, "feedback": ""}
    client = build_client(
        finished("completed", "Published as sprint 42."),
        records=SPRINT_PUBLISHED,
        tasks=tasks,
        development_records={"d1": [code_approved]},
    )
    client.post("/api/sprint/planning", json=START)

    response = client.get("/api/sprint/burndown")

    assert response.status_code == 200
    burndown = response.json()
    assert (burndown["start"], burndown["end"], burndown["total_hours"]) == ("2026-12-02", "2026-12-09", 11.5)
    assert (burndown["tasks"], burndown["completed_tasks"], burndown["completion_rate"]) == (3, 1, 0.333)
    assert len(burndown["burndown"]) == 8
    assert burndown["burndown"][:4] == [
        {"day": "2026-12-02", "ideal": 11.5, "remaining": 11.5},
        {"day": "2026-12-03", "ideal": 9.857, "remaining": 7.5},
        {"day": "2026-12-04", "ideal": 8.214, "remaining": 7.5},
        {"day": "2026-12-05", "ideal": 6.571, "remaining": None},
    ]
    assert client.get("/api/sprint/burndown", params={"sprint": 1}).status_code == 200


def test_no_burndown_before_the_sprint_is_published():
    client = build_client(waiting())
    assert client.get("/api/sprint/burndown").status_code == 404

    client.post("/api/sprint/planning", json=START)

    response = client.get("/api/sprint/burndown")
    assert (response.status_code, response.json()["detail"]) == (409, "Sprint 1 has no completed planning yet")
    assert client.get("/api/sprint/burndown", params={"sprint": 9}).status_code == 404


def test_planning_of_another_machine_is_read_only():
    sprints = MemorySprintRepository()
    build_client(waiting(), sprints=sprints, machine="other-machine").post("/api/sprint/planning", json=START)
    client = build_client(sprints=sprints)

    assert client.get("/api/sprint/planning").json()["mine"] is False
    assert client.post("/api/sprint/planning/answer", json={"answer": "yes"}).status_code == 403
    assert client.post("/api/sprint/planning/abandon").status_code == 403


def test_a_stopped_planning_of_another_machine_cannot_be_retried():
    sprints = MemorySprintRepository()
    build_client(RuntimeError("LLM down"), sprints=sprints, machine="other-machine").post(
        "/api/sprint/planning", json=START
    )

    response = build_client(sprints=sprints).post("/api/sprint/planning/retry")

    assert response.status_code == 403


def test_a_running_planning_cannot_be_answered_or_abandoned():
    client = build_client(waiting(), run_in_background=lambda job: None)
    client.post("/api/sprint/planning", json=START)

    assert client.post("/api/sprint/planning/answer", json={"answer": "yes"}).status_code == 409
    assert client.post("/api/sprint/planning/abandon").status_code == 409


def test_before_any_planning_there_is_no_sprint():
    client = build_client()

    assert client.get("/api/sprint").status_code == 404
    assert client.get("/api/sprint/planning").status_code == 404
    assert client.post("/api/sprint/planning/answer", json={"answer": "yes"}).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"capacity": 0, "weeks": 2},  # NotPositive, from the domain
        {"capacity": 20, "weeks": -1},  # NotPositive, from the domain
        {"capacity": "many", "weeks": 2},  # not a number, from pydantic
        {"capacity": 20},  # no weeks, from pydantic
    ],
)
def test_start_rejects_bad_numbers(body):
    response = build_client(waiting()).post("/api/sprint/planning", json=body)

    assert response.status_code == 422


@pytest.mark.parametrize(
    "backlog, status_code",
    [
        (FakeProductBacklog([]), 409),  # EmptyBacklog
        (UnreachableJira(), 502),  # Jira fails while the backlog is read, before the background
    ],
)
def test_start_errors_of_the_product_backlog(backlog, status_code):
    response = build_client(waiting(), backlog=backlog).post("/api/sprint/planning", json=START)

    assert response.status_code == status_code
    assert "detail" in response.json()


KICKOFF_MISSING = "The kickoff is not done: generate the backlog and finish it before planning a sprint"


def test_start_without_the_kickoff_answers_409_and_saves_no_sprint():
    client = build_client(waiting(), backlogs=MemoryBacklogRepository())

    response = client.post("/api/sprint/planning", json=START)

    assert (response.status_code, response.json()["detail"]) == (409, KICKOFF_MISSING)
    assert client.get("/api/sprint").status_code == 404


def test_the_kickoff_is_checked_before_reading_the_product_backlog():
    client = build_client(waiting(), backlog=UnreachableJira(), backlogs=MemoryBacklogRepository())

    assert client.post("/api/sprint/planning", json=START).status_code == 409


def test_the_next_sprint_cannot_start_while_tasks_of_the_sprint_are_pending():
    client = build_client(finished("completed", "Published as sprint 42."), waiting(), tasks=done_tasks("TASK-1"))
    client.post("/api/sprint/planning", json=START)

    assert client.get("/api/sprint").json()["pending_tasks"] == ["TASK-2", "TASK-3"]
    response = client.post("/api/sprint/planning", json=START)
    assert response.status_code == 409
    assert response.json()["detail"] == "Sprint 1 still has tasks to complete: TASK-2, TASK-3"


class CountingSprints(MemorySprintRepository):
    def __init__(self):
        super().__init__()
        self.reads = 0

    def current(self):
        self.reads += 1
        return super().current()


def test_the_sprint_and_its_pending_tasks_come_from_one_read_of_the_current_sprint():
    sprints = CountingSprints()
    client = build_client(finished("completed", "Published as sprint 42."), sprints=sprints)
    client.post("/api/sprint/planning", json=START)
    sprints.reads = 0

    client.get("/api/sprint")

    assert sprints.reads == 1


def test_with_every_task_completed_the_next_sprint_starts():
    client = build_client(
        finished("completed", "Published as sprint 42."), waiting(), tasks=done_tasks("TASK-1", "TASK-2", "TASK-3")
    )
    client.post("/api/sprint/planning", json=START)

    assert client.get("/api/sprint").json()["pending_tasks"] == []
    assert client.post("/api/sprint/planning", json=START).json()["sprint_number"] == 2


@pytest.mark.parametrize(
    "method, path, body, status_code",
    [
        ("post", "/api/sprint/planning", START, 409),  # a planning is open
        ("post", "/api/sprint/planning/retry", None, 409),  # waiting, not stopped
        ("get", "/api/sprint/planning/records", None, 409),  # no finished planning yet
        ("get", "/api/sprint/planning/metrics", None, 409),  # no finished planning yet
        ("post", "/api/sprint/planning/answer", {}, 422),  # no answer in the body
    ],
)
def test_errors(method, path, body, status_code):
    client = build_client(waiting())
    client.post("/api/sprint/planning", json=START)

    response = client.request(method, path, json=body)

    assert response.status_code == status_code
    assert "detail" in response.json()


def test_openapi_describes_the_planning_routes():
    paths = build_client().get("/openapi.json").json()["paths"]

    assert "/api/sprint" in paths
    assert "/api/sprint/planning/answer" in paths
    assert "/api/sprint/planning/records" in paths
    assert "/api/sprint/burndown" in paths


def test_questions_with_options_are_answered_with_one_answer_each():
    client = build_client(waiting(ASKS, [LANGUAGE]), finished("completed", "Published as sprint 42."))
    client.post("/api/sprint/planning", json=START)
    assert client.get("/api/sprint/planning").json()["questions"] == [LANGUAGE]
    assert client.post("/api/sprint/planning/answer", json={"answers": [PYTHON]}).status_code == 202


def test_a_text_answer_to_questions_with_options_is_422_and_the_planning_keeps_waiting():
    client = build_client(waiting(ASKS, [LANGUAGE]))
    client.post("/api/sprint/planning", json=START)
    assert client.post("/api/sprint/planning/answer", json={"answer": "Python"}).status_code == 422
    assert client.get("/api/sprint/planning").json()["status"] == "waiting"
