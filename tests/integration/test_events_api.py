import json
import threading
import time

from fastapi.testclient import TestClient

from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.agent_run import AgentEvent
from agent_flow.infrastructure.agent_event_log.memory import MemoryAgentEventLog
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from agent_flow.infrastructure.sprint_repository.memory import MemorySprintRepository
from agent_flow.infrastructure.task_repository.memory import MemoryTaskRepository
from agent_flow.interfaces.api.app import create_app
from agent_flow.interfaces.api.routers import tasks as tasks_router
from tests.fakes import FakeDevelopmentWorkflow, FakePlanningWorkflow, FakeProductBacklog, FakeStoryWorkflow, waiting

MACHINE = "this-machine"
DEVELOPMENT = "/api/tasks/SCRUM-1/development"
EVENTS = f"{DEVELOPMENT}/events"
READ = AgentEvent("tool", "read: a.py", "code")
TEXT = AgentEvent("text", "Done.", "Done.")


class PublishingWorkflow(FakeDevelopmentWorkflow):
    """Each step publishes the events, like the Developer while it works, then waits for an answer."""

    def __init__(self, log, events, pause=0.0):
        super().__init__([waiting("Is the plan OK?")])
        self.log = log
        self.events = events
        self.pause = pause

    def start(self, development_id, task_key):
        for event in self.events:
            self.log.add(event)
            time.sleep(self.pause)
        return super().start(development_id, task_key)


def run_now(job):
    job()


def run_in_thread(job):
    threading.Thread(target=job, daemon=True).start()


def build_client(workflow=None, log=None, tasks=None, run_in_background=run_now):
    log = log or MemoryAgentEventLog()
    service = TaskDevelopment(tasks or MemoryTaskRepository(), workflow or FakeDevelopmentWorkflow([waiting()]), log, MACHINE, run_in_background)
    user_stories = UserStories(MemoryBacklogRepository(), FakeStoryWorkflow(), MACHINE, run_now)
    sprint_planning = SprintPlanning(MemorySprintRepository(), FakeProductBacklog(), FakePlanningWorkflow(), MACHINE, run_now)
    return TestClient(create_app(task_development=service, user_stories=user_stories, sprint_planning=sprint_planning))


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


def test_the_stream_sends_the_events_of_the_development_then_the_end_of_the_step():
    log = MemoryAgentEventLog()
    client = build_client(PublishingWorkflow(log, [READ, TEXT]), log)
    client.post(DEVELOPMENT)

    assert read_stream(client) == [
        ("message", "0", {"kind": "tool", "title": "read: a.py", "detail": "code"}),
        ("message", "1", {"kind": "text", "title": "Done.", "detail": "Done."}),
        ("end", None, {"status": "waiting"}),
    ]


def test_the_stream_follows_a_running_step_until_it_ends(monkeypatch):
    monkeypatch.setattr(tasks_router, "EVENTS_POLL_SECONDS", 0.01)
    log = MemoryAgentEventLog()
    client = build_client(PublishingWorkflow(log, [READ, TEXT], pause=0.1), log, run_in_background=run_in_thread)
    client.post(DEVELOPMENT)

    events = read_stream(client)

    assert [(event, data.get("title"), data.get("status")) for event, _, data in events] == [
        ("message", "read: a.py", None),
        ("message", "Done.", None),
        ("end", None, "waiting"),
    ]


def test_a_reconnection_continues_after_the_last_event_received():
    log = MemoryAgentEventLog()
    client = build_client(PublishingWorkflow(log, [READ, TEXT]), log)
    client.post(DEVELOPMENT)

    events = read_stream(client, headers={"Last-Event-ID": "0"})

    assert [(event, event_id) for event, event_id, _ in events] == [("message", "1"), ("end", None)]


def test_the_development_of_another_machine_has_no_events():
    tasks = MemoryTaskRepository()
    log = MemoryAgentEventLog()
    other = TaskDevelopment(tasks, PublishingWorkflow(log, [READ]), log, "other-machine", run_now)
    other.start("SCRUM-1")
    client = build_client(log=log, tasks=tasks)

    assert read_stream(client) == [("end", None, {"status": "waiting"})]


def test_a_task_without_development_answers_404_before_the_stream():
    client = build_client()

    assert client.get(EVENTS).status_code == 404
