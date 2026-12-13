import base64

import pytest
from fastapi.testclient import TestClient

from agent_flow.application.ports import UnreadableDocument
from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import APPROVED, new_story
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from agent_flow.interfaces.api.schemas.backlog import MAX_DOCUMENT_BASE64
from tests.fakes import (
    QUESTION,
    FakeDevelopmentWorkflow,
    FakeDocumentReader,
    FakePlanningWorkflow,
    FakeProductBacklog,
    FakeQuestionnaires,
    FakeStoryWorkflow,
    reviewed,
    waiting,
)

MACHINE = "this-machine"
GENERATE = {"instruction": "Write the stories", "context": "A course platform"}
DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def run_now(job):
    job()


def approved(number):
    return {**new_story(number, DRAFT), "status": APPROVED}


def build_client(*steps, backlogs=None, machine=MACHINE, run_in_background=run_now, records=(), document_reader=None):
    workflow = FakeStoryWorkflow(steps, records)
    user_stories = UserStories(backlogs or MemoryBacklogRepository(), workflow, machine, run_in_background)
    task_development = TaskDevelopment(MemoryTaskRepository(), MemorySprintRepository(), FakeDevelopmentWorkflow(), MemoryDevelopmentHistory(), machine, run_now)
    sprint_planning = SprintPlanning(
        MemorySprintRepository(), MemoryTaskRepository(), FakeProductBacklog(), MemoryBacklogRepository(), FakePlanningWorkflow(), machine, run_now
    )
    sprint_burndown = SprintBurndown(MemorySprintRepository(), FakePlanningWorkflow(), MemoryTaskRepository(), FakeDevelopmentWorkflow())
    surveys = Surveys(FakeQuestionnaires(), MemorySurveyRepository(), MemoryTaskRepository(), MemorySprintRepository(), MemoryBacklogRepository(), machine)
    return TestClient(
        create_app(
            task_development=task_development,
            user_stories=user_stories,
            sprint_planning=sprint_planning,
            sprint_burndown=sprint_burndown,
            surveys=surveys,
            connections=Connections([]),
            document_reader=document_reader or FakeDocumentReader(),
        )
    )


def test_generate_answers_202_and_the_step_runs_in_the_background():
    client = build_client(waiting("Who uses it?"))

    response = client.post("/api/backlog", json=GENERATE)

    assert response.status_code == 202
    assert (response.json()["flow"], response.json()["status"], response.json()["mine"]) == ("generate", "running", True)
    run = client.get("/api/backlog/run").json()
    assert (run["status"], run["question"]) == ("waiting", "Who uses it?")


def test_answer_until_the_stories_are_saved():
    client = build_client(waiting(), reviewed(new=[approved(1)], published={"US-1": "FAKE-1"}))
    client.post("/api/backlog", json=GENERATE)

    assert client.post("/api/backlog/run/answer", json={"answer": "aprobar"}).status_code == 202

    backlog = client.get("/api/backlog").json()
    assert backlog["run"]["status"] == "finished"
    assert backlog["run"]["summary"] == "US-1: saved as FAKE-1"
    assert [(story["id"], story["status"], story["tracker_key"]) for story in backlog["stories"]] == [
        ("US-1", APPROVED, "FAKE-1")
    ]
    assert "feedback_history" not in backlog["stories"][0]


def test_questions_with_options_are_answered_with_one_answer_each():
    client = build_client(waiting("The Product Owner asks:", [QUESTION]), reviewed())
    client.post("/api/backlog", json=GENERATE)
    assert client.get("/api/backlog/run").json()["questions"] == [QUESTION]

    assert client.post("/api/backlog/run/answer", json={"answer": "Teachers"}).status_code == 422
    answers = [{"selected": ["Teachers"], "other": "", "unknown": False}]
    assert client.post("/api/backlog/run/answer", json={"answers": answers}).status_code == 202

    assert client.get("/api/backlog/run").json()["status"] == "finished"


def test_add_and_refine_start_their_flows():
    client = build_client(reviewed(new=[approved(1)]), reviewed(), reviewed())
    client.post("/api/backlog", json=GENERATE)

    added = client.post("/api/backlog/stories", json={"request": "Students can log out"})
    refined = client.post("/api/backlog/stories/US-1/refine", json={"feedback": "Add SSO"})

    assert (added.status_code, added.json()["flow"]) == (202, "add")
    assert (refined.status_code, refined.json()["flow"]) == (202, "refine")


def test_a_story_is_added_only_after_the_kickoff():
    client = build_client(waiting())
    client.post("/api/backlog", json=GENERATE)

    response = client.post("/api/backlog/stories", json={"request": "Students can log out"})

    assert response.status_code == 409
    assert response.json()["detail"] == "The kickoff is not done: generate the backlog and finish it before adding a story"


def test_retry_and_abandon():
    client = build_client(RuntimeError("API down"), waiting())
    client.post("/api/backlog", json=GENERATE)
    assert client.get("/api/backlog/run").json()["status"] == "stopped"

    assert client.post("/api/backlog/run/retry").status_code == 202
    assert client.get("/api/backlog/run").json()["status"] == "waiting"

    response = client.post("/api/backlog/run/abandon")
    assert (response.status_code, response.json()["status"]) == (200, "abandoned")


def test_run_of_another_machine_is_read_only():
    backlogs = MemoryBacklogRepository()
    build_client(waiting(), backlogs=backlogs, machine="other-machine").post("/api/backlog", json=GENERATE)
    client = build_client(backlogs=backlogs)

    assert client.get("/api/backlog/run").json()["mine"] is False
    assert client.post("/api/backlog/run/answer", json={"answer": "yes"}).status_code == 403
    assert client.post("/api/backlog/run/abandon").status_code == 403


def test_a_stopped_run_of_another_machine_cannot_be_retried():
    backlogs = MemoryBacklogRepository()
    build_client(RuntimeError("API down"), backlogs=backlogs, machine="other-machine").post("/api/backlog", json=GENERATE)

    response = build_client(backlogs=backlogs).post("/api/backlog/run/retry")

    assert response.status_code == 403


def test_a_running_run_cannot_be_answered_or_abandoned():
    client = build_client(waiting(), run_in_background=lambda job: None)
    client.post("/api/backlog", json=GENERATE)

    assert client.post("/api/backlog/run/answer", json={"answer": "yes"}).status_code == 409
    assert client.post("/api/backlog/run/abandon").status_code == 409


def test_a_backlog_without_runs_has_no_current_run():
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "A course platform"))

    backlog = build_client(backlogs=backlogs).get("/api/backlog")

    assert (backlog.status_code, backlog.json()["run"]) == (200, None)


def test_the_backlog_shows_its_product_goal():
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "A course platform", product_goal="Students follow their courses."))

    backlog = build_client(backlogs=backlogs).get("/api/backlog").json()

    assert backlog["product_goal"] == "Students follow their courses."


def test_the_backlog_says_when_the_kickoff_is_done():
    client = build_client(waiting(), reviewed(new=[approved(1)], published={"US-1": "FAKE-1"}))
    client.post("/api/backlog", json=GENERATE)
    assert client.get("/api/backlog").json()["kickoff_done"] is False

    client.post("/api/backlog/run/answer", json={"answer": "aprobar"})

    assert client.get("/api/backlog").json()["kickoff_done"] is True


def test_before_generating_there_is_no_backlog():
    client = build_client()

    assert client.get("/api/backlog").status_code == 404
    assert client.post("/api/backlog/stories", json={"request": "log out"}).status_code == 404
    assert client.get("/api/backlog/records").status_code == 404
    assert client.get("/api/backlog/metrics").status_code == 404


@pytest.mark.parametrize(
    "method, path, body, status_code",
    [
        ("post", "/api/backlog", GENERATE, 409),  # the backlog already exists
        ("post", "/api/backlog/stories", {"request": "log out"}, 409),  # the kickoff is not done
        ("post", "/api/backlog/stories/US-9/refine", {"feedback": "SSO"}, 404),  # no such story
        ("post", "/api/backlog/run/retry", None, 409),  # waiting, not stopped
        ("post", "/api/backlog/run/answer", {}, 422),  # no answer in the body
        ("post", "/api/backlog", {"instruction": "Write"}, 422),  # no context
    ],
)
def test_errors(method, path, body, status_code):
    client = build_client(waiting())
    client.post("/api/backlog", json=GENERATE)

    response = client.request(method, path, json=body)

    assert response.status_code == status_code
    assert "detail" in response.json()


def test_openapi_describes_the_backlog_routes():
    paths = build_client().get("/openapi.json").json()["paths"]

    assert "/api/backlog/stories/{story_id}/refine" in paths
    assert "/api/backlog/run/answer" in paths
    assert "/api/backlog/records" in paths
    assert "/api/backlog/metrics" in paths


def test_records_of_the_finished_runs_with_their_flow():
    client = build_client(reviewed(), waiting(), records=[{"kind": "agent_run", "at": "now"}])
    client.post("/api/backlog", json=GENERATE)
    client.post("/api/backlog/stories", json={"request": "log out"})  # still waiting: left out

    records = client.get("/api/backlog/records").json()

    assert [(r["kind"], r["workflow"]) for r in records] == [("agent_run", "generate")]


def test_metrics_of_each_flow_of_the_finished_runs():
    review = {
        "kind": "human_review",
        "at": "now",
        "stage": "story",
        "approved": True,
        "feedback": "",
        "story": "US-1",
        "status": "approved",
    }
    client = build_client(reviewed(), waiting(), records=[review])
    client.post("/api/backlog", json=GENERATE)
    client.post("/api/backlog/stories", json={"request": "log out"})  # still waiting: left out

    metrics = client.get("/api/backlog/metrics").json()

    assert (metrics["generate"]["runs"], metrics["generate"]["story_acceptance_rate"]) == (1, 1.0)
    assert (metrics["generate"]["story_rejection_rate"], metrics["generate"]["story_limit_rate"]) == (0.0, 0.0)
    assert metrics["stories"] == [{"story": "US-1", "refinements": 0}]
    assert (metrics["generate"]["product_goal_iterations"], metrics["generate"]["total_tokens"]) == (None, 0)
    assert (metrics["add"]["runs"], metrics["add"]["story_acceptance_rate"]) == (0, None)
    assert (metrics["refine"]["refined_versions"], metrics["refine"]["average_refinements_to_approve"]) == (0, None)


PDF = b"%PDF-1.4 fake"
ENCODED = base64.b64encode(PDF).decode()


def test_generate_reads_the_document_as_the_context():
    reader = FakeDocumentReader(text="Text of the PDF")
    client = build_client(waiting(), document_reader=reader)

    response = client.post("/api/backlog", json={"instruction": "Write the stories", "document": ENCODED})

    assert response.status_code == 202
    assert reader.received == [PDF]
    assert client.get("/api/backlog").json()["context"] == "Text of the PDF"


def test_an_unreadable_document_answers_422():
    reader = FakeDocumentReader(error=UnreadableDocument("The document has no text to read"))
    client = build_client(waiting(), document_reader=reader)

    response = client.post("/api/backlog", json={"instruction": "Write the stories", "document": ENCODED})

    assert response.status_code == 422
    assert response.json()["detail"] == "The document has no text to read"
    assert client.get("/api/backlog").status_code == 404


def test_context_and_document_together_answer_422():
    reader = FakeDocumentReader()
    client = build_client(waiting(), document_reader=reader)

    response = client.post("/api/backlog", json={**GENERATE, "document": ENCODED})

    assert response.status_code == 422
    assert reader.received == []


def test_a_document_over_the_limit_answers_422():
    reader = FakeDocumentReader()
    client = build_client(waiting(), document_reader=reader)

    document = "A" * (MAX_DOCUMENT_BASE64 + 4)
    response = client.post("/api/backlog", json={"instruction": "Write the stories", "document": document})

    assert response.status_code == 422
    assert reader.received == []


def test_a_document_that_is_not_base64_answers_422():
    reader = FakeDocumentReader()
    client = build_client(waiting(), document_reader=reader)

    response = client.post("/api/backlog", json={"instruction": "Write the stories", "document": "no-es-base64!"})

    assert response.status_code == 422
    assert reader.received == []
