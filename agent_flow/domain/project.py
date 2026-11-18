from typing import TypedDict

from agent_flow.domain.ceremony import Ceremony


class Project(TypedDict):
    id: str
    name: str
    jira_project_key: str
    repo_url: str
    context: str
    current_ceremony: Ceremony
    current_sprint: str | None
