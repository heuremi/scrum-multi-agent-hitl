import json
from pathlib import Path

from agent_flow.application.ports import StoryTracker, StoryTrackerError
from agent_flow.domain.sprint_plan import task_description

STORY = "Story"
SUBTASK = "Subtask"


class MockJiraStoryTracker(StoryTracker):
    """Mock Jira that saves issues in a JSON file."""

    def __init__(self, path, project_key="MOCK"):
        self.path = Path(path)
        self.project_key = project_key
        self.sprints_path = self.path.with_name(f"{self.path.stem}_sprints.json")

    def _load(self):
        if not self.path.exists():
            return []                         # no issues yet
        return json.loads(self.path.read_text(encoding="utf-8"))

    def create_story(self, summary, description):
        issues = self._load()
        key = f"{self.project_key}-{len(issues) + 1}"       # MOCK-1, MOCK-2, ...
        issues.append({"key": key, "summary": summary, "description": description})
        self._save(issues)
        return key

    def update_story(self, key, summary, description):
        issues = self._load()
        issue = next((issue for issue in issues if issue["key"] == key), None)
        if issue is None:
            raise ValueError(f"{key} is not in the mock Jira")
        issue.update(summary=summary, description=description)
        self._save(issues)

    def _save(self, issues):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")

    def backlog(self):
        """Stories outside any sprint, in the order they were created."""
        return [
            {
                "key": issue["key"],
                "summary": issue["summary"],
                "description": issue["description"],
                "story_points": issue.get("story_points"),
            }
            for issue in self._load()
            if issue.get("type", STORY) == STORY and issue.get("sprint") is None
        ]

    def create_sprint(self, name, goal, start, end):
        """The sprints go in a second file next to the issues, so the issues file keeps its format."""
        sprints = json.loads(self.sprints_path.read_text(encoding="utf-8")) if self.sprints_path.exists() else []
        sprint_id = str(len(sprints) + 1)
        sprints.append({"id": sprint_id, "name": name, "goal": goal, "start": start.isoformat(), "end": end.isoformat()})
        self.sprints_path.parent.mkdir(parents=True, exist_ok=True)
        self.sprints_path.write_text(json.dumps(sprints, ensure_ascii=False, indent=2), encoding="utf-8")
        return sprint_id

    def move_to_sprint(self, sprint_id, story_keys):
        issues = self._load()
        for key in story_keys:
            self._issue(issues, key)["sprint"] = sprint_id
        self._save(issues)

    def set_story_points(self, story_key, points):
        issues = self._load()
        self._issue(issues, story_key)["story_points"] = points
        self._save(issues)

    def create_task(self, story_key, task):
        issues = self._load()
        self._issue(issues, story_key)
        key = f"{self.project_key}-{len(issues) + 1}"
        issues.append(
            {
                "key": key,
                "type": SUBTASK,
                "parent": story_key,
                "summary": task["summary"],
                "description": task_description(task),
                "hours": task["hours"],
            }
        )
        self._save(issues)
        return key

    @staticmethod
    def _issue(issues, key):
        for issue in issues:
            if issue["key"] == key:
                return issue
        raise StoryTrackerError(f"{key} is not in the mock Jira")
