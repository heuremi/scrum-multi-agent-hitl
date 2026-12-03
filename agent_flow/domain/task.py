import re
from dataclasses import dataclass, field

from agent_flow.domain.development import Development, Status

# An issue key: project key, a hyphen and the issue number (PROJ-123).
ISSUE_KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9]+-[0-9]+")


class InvalidIssueKeyError(ValueError):
    """The text is not an issue key. Its own type lets interfaces tell it apart from other errors."""


def normalize_issue_key(text: str) -> str:
    """Return the key without spaces and in uppercase. Raise InvalidIssueKeyError if it is not an issue key."""
    key = text.strip().upper()
    if not ISSUE_KEY_PATTERN.fullmatch(key):
        raise InvalidIssueKeyError(f"{text!r} is not an issue key")
    return key


def is_task_branch(branch: str, issue_key: str) -> bool:
    pattern = r"(?<![A-Za-z0-9])" + re.escape(issue_key) + r"(?!\d)"
    return re.search(pattern, branch, re.IGNORECASE) is not None


class TaskAlreadyDone(Exception):
    def __init__(self, key: str):
        super().__init__(f"{key} already has a completed development")


class TaskInProgress(Exception):
    def __init__(self, key: str):
        super().__init__(f"{key} already has an open development")


class NoDevelopment(Exception):
    def __init__(self, key: str):
        super().__init__(f"{key} has no development")


@dataclass
class Task:
    key: str
    developments: list[Development] = field(default_factory=list)

    def start_development(self, development_id: str, machine: str) -> Development:
        if self.is_done():
            raise TaskAlreadyDone(self.key)
        if self.open_development():
            raise TaskInProgress(self.key)
        development = Development(development_id, self.key, machine)
        self.developments.append(development)
        return development

    def current_development(self) -> Development:
        if not self.developments:
            raise NoDevelopment(self.key)
        return self.developments[-1]

    def finished_developments(self) -> list[Development]:
        """The finished developments, completed or not, in order; the open, stopped and abandoned ones are left out."""
        return [development for development in self.developments if development.status == Status.FINISHED]

    def is_done(self) -> bool:
        return any(development.is_completed() for development in self.developments)

    def open_development(self) -> Development | None:
        return next((development for development in self.developments if development.is_open()), None)
