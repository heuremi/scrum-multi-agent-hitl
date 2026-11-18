import pytest
from fastapi.testclient import TestClient

from agent_flow.interfaces.api.app import create_app
from tests.fakes import FakeSessionService

client = TestClient(create_app(session_service=FakeSessionService()))

SKELETON_ROUTES = [
    ("get", "/api/sessions"),
    ("get", "/api/sessions/t1"),
    ("get", "/api/sessions/t1/events"),
    ("post", "/api/sessions/t1/retry"),
    ("post", "/api/sessions/t1/stop"),
    ("post", "/api/sessions/t1/abandon"),
    ("get", "/api/sessions/t1/records"),
    ("get", "/api/project"),
    ("post", "/api/project/advance"),
    ("get", "/api/tasks"),
]


@pytest.mark.parametrize("method, path", SKELETON_ROUTES)
def test_skeleton_routes_answer_not_implemented(method, path):
    assert getattr(client, method)(path).status_code == 501


def test_bodies_are_validated_before_the_route_runs():
    assert client.post("/api/sessions", json={}).status_code == 422
    assert client.post("/api/sessions", json={"ceremony": "implementation", "subject": "SCRUM-1"}).status_code == 501
    assert client.post("/api/sessions/t1/reply", json={"reply": "yes"}).status_code == 501


def test_openapi_describes_the_contract():
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/sessions/{thread_id}/reply" in paths
    assert "/api/project/advance" in paths
