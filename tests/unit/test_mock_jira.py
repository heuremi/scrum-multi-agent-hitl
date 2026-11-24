import pytest

from agent_flow.infrastructure.story_tracker.mock_jira import MockJiraStoryTracker


def test_create_story_numbers_the_issues(tmp_path):
    tracker = MockJiraStoryTracker(tmp_path / "jira.json")
    assert tracker.create_story("First", "...") == "MOCK-1"
    assert tracker.create_story("Second", "...") == "MOCK-2"


def test_update_story_changes_only_that_issue(tmp_path):
    tracker = MockJiraStoryTracker(tmp_path / "jira.json")
    tracker.create_story("First", "Old")
    tracker.create_story("Second", "Untouched")

    tracker.update_story("MOCK-1", "First, refined", "New")

    assert tracker._load() == [
        {"key": "MOCK-1", "summary": "First, refined", "description": "New"},
        {"key": "MOCK-2", "summary": "Second", "description": "Untouched"},
    ]


def test_update_story_fails_for_an_unknown_key(tmp_path):
    with pytest.raises(ValueError):
        MockJiraStoryTracker(tmp_path / "jira.json").update_story("MOCK-9", "Summary", "Description")
