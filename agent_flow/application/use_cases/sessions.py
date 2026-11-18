from agent_flow.application.ports import SessionService, SessionStatus
from agent_flow.domain.task import normalize_issue_key


def start_session(sessions: SessionService, issue_key: str) -> SessionStatus:
    """Raise InvalidIssueKeyError if issue_key is not a Jira issue key."""
    return sessions.start(normalize_issue_key(issue_key))
