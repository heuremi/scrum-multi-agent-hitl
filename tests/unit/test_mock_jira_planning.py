import json
from datetime import date

import pytest

from agent_flow.application.ports import StoryTrackerError
from agent_flow.infrastructure.story_tracker.mock_jira import MockJiraStoryTracker

TASK = {"summary": "Create the form", "description": "Build it.", "acceptance_criteria": ["It shows two fields"], "hours": 4}


def test_created_stories_are_in_the_backlog_in_order(tmp_path):
    tracker = MockJiraStoryTracker(tmp_path / "jira.json")

    tracker.create_story("Log in", "As a user I want to log in.")
    tracker.create_story("Log out", "As a user I want to log out.")

    assert tracker.backlog() == [
        {"key": "MOCK-1", "summary": "Log in", "description": "As a user I want to log in.", "story_points": None},
        {"key": "MOCK-2", "summary": "Log out", "description": "As a user I want to log out.", "story_points": None},
    ]


def test_stories_moved_to_a_sprint_leave_the_backlog_with_their_points(tmp_path):
    path = tmp_path / "jira.json"
    tracker = MockJiraStoryTracker(path)
    tracker.create_story("Log in", "")
    tracker.create_story("Log out", "")

    sprint_id = tracker.create_sprint("Sprint 1", "Users can log in.", date(2026, 11, 24), date(2026, 12, 8))
    tracker.move_to_sprint(sprint_id, ["MOCK-1"])
    tracker.set_story_points("MOCK-1", 3)

    assert [item["key"] for item in tracker.backlog()] == ["MOCK-2"]
    assert json.loads((tmp_path / "jira_sprints.json").read_text(encoding="utf-8")) == [
        {"id": "1", "name": "Sprint 1", "goal": "Users can log in.", "start": "2026-11-24", "end": "2026-12-08"}
    ]
    issue = json.loads(path.read_text(encoding="utf-8"))[0]
    assert (issue["sprint"], issue["story_points"]) == ("1", 3)


def test_tasks_are_created_under_their_story_and_are_not_backlog_stories(tmp_path):
    path = tmp_path / "jira.json"
    tracker = MockJiraStoryTracker(path)
    tracker.create_story("Log in", "")

    key = tracker.create_task("MOCK-1", TASK)

    assert key == "MOCK-2"
    assert [item["key"] for item in tracker.backlog()] == ["MOCK-1"]
    task = json.loads(path.read_text(encoding="utf-8"))[1]
    assert (task["parent"], task["hours"]) == ("MOCK-1", 4)
    assert task["description"] == "Build it.\n\nAcceptance criteria:\n1. It shows two fields"


def test_an_unknown_story_is_an_error(tmp_path):
    with pytest.raises(StoryTrackerError):
        MockJiraStoryTracker(tmp_path / "jira.json").set_story_points("MOCK-9", 3)
