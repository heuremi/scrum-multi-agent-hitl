import json
import threading
import time

from fastapi.testclient import TestClient

from agent_flow.application.use_cases.connections import Connections
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.survey import Surveys
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.development import DevelopmentEvent, EventKind
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from agent_flow.interfaces.api.routers import tasks as tasks_router
from tests.fakes import (
    FakeDevelopmentWorkflow,
    FakeDocumentReader,
    FakePlanningWorkflow,
    FakeProductBacklog,
    FakeQuestionnaires,
    FakeStoryWorkflow,
    planned_sprints,
    waiting,
)

MACHINE = "this-machine"
DEVELOPMENT = "/api/tasks/SCRUM-1/development"
EVENTS = f"{DEVELOPMENT}/events"
RUN = DevelopmentEvent(EventKind.RUN, "plan")
READ = DevelopmentEvent(EventKind.TOOL, "read: a.py", "code")
TEXT = DevelopmentEvent(EventKind.TEXT, "Done.", "Done.")


class PublishingWorkflow(FakeDevelopmentWorkflow):
    """Each step publishes the events, like the Developer while it works, then waits for an answer."""

    def __init__(self, history, events, pause=0.0):
        super().__init__([waiting("Is the plan OK?")])
        self.history = history
        self.events = events
        self.pause = pause

    def start(self, development_id, task_key, on_stage):
        for event in self.events:
            self.history.add_agent_event(event)
            time.sleep(self.pause)
        return super().start(development_id, task_key, on_stage)


def run_now(job):
    job()


def run_in_thread(job):
    threading.Thread(target=job, daemon=True).start()


def build_client(workflow=None, history=None, tasks=None, run_in_background=run_now):
    history = history or MemoryDevelopmentHistory()
    workflow = workflow or FakeDevelopmentWorkflow([waiting()])
    service = TaskDevelopment(tasks or MemoryTaskRepository(), planned_sprints("SCRUM-1", "SCRUM-2"), workflow, history, MACHINE, run_in_background)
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


def read_stream(client, headers=None):
    """The events of the stream as (event, id, data)."""
    with client.stream("GET", EVENTS, headers=headers) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = response.read().decode()
    events = []
    for block in body.split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if not line.startswith(":"))
        if fields:
            events.append((fields.get("event", "message"), fields.get("id"), json.loads(fields["data"])))
    return events


def test_the_stream_sends_the_history_of_the_development_then_the_end_of_the_step():
    history = MemoryDevelopmentHistory()
    client = build_client(PublishingWorkflow(history, [RUN, READ]), history)
    client.post(DEVELOPMENT)

    assert read_stream(client) == [
        ("message", "0", {"kind": "run", "title": "plan", "detail": ""}),
        ("message", "1", {"kind": "tool", "title": "read: a.py", "detail": "code"}),
        ("message", "2", {"kind": "question", "title": "", "detail": "Is the plan OK?"}),
        ("end", None, {"status": "waiting"}),
    ]


def test_the_stream_follows_a_running_step_until_it_ends(monkeypatch):
    monkeypatch.setattr(tasks_router, "EVENTS_POLL_SECONDS", 0.01)
    history = MemoryDevelopmentHistory()
    client = build_client(PublishingWorkflow(history, [READ, TEXT], pause=0.1), history, run_in_background=run_in_thread)
    client.post(DEVELOPMENT)

    events = read_stream(client)

    assert [(event, data.get("kind"), data.get("status")) for event, _, data in events] == [
        ("message", "tool", None),
        ("message", "text", None),
        ("message", "question", None),
        ("end", None, "waiting"),
    ]


def test_a_reconnection_continues_after_the_last_event_received():
    history = MemoryDevelopmentHistory()
    client = build_client(PublishingWorkflow(history, [READ, TEXT]), history)
    client.post(DEVELOPMENT)

    events = read_stream(client, headers={"Last-Event-ID": "0"})

    assert [(event, event_id) for event, event_id, _ in events] == [("message", "1"), ("message", "2"), ("end", None)]


def test_the_development_of_another_machine_shows_its_history():
    tasks = MemoryTaskRepository()
    history = MemoryDevelopmentHistory()
    other = TaskDevelopment(tasks, planned_sprints("SCRUM-1"), PublishingWorkflow(history, [READ]), history, "other-machine", run_now)
    other.start("SCRUM-1")
    client = build_client(history=history, tasks=tasks)

    assert [(event, data.get("kind")) for event, _, data in read_stream(client)] == [
        ("message", "tool"),
        ("message", "question"),
        ("end", None),
    ]


def test_a_task_without_development_answers_404_before_the_stream():
    client = build_client()

    assert client.get(EVENTS).status_code == 404
