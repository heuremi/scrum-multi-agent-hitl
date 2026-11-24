import json
from pathlib import Path

from agent_flow.application.ports import StoryTracker


class MockJiraStoryTracker(StoryTracker):
    """Mock Jira that saves issues in a JSON file."""

    def __init__(self, path, project_key="MOCK"):
        self.path = Path(path)
        self.project_key = project_key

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