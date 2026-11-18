from pydantic import BaseModel

from agent_flow.domain.ceremony import Ceremony
from agent_flow.domain.project import Project


class ProjectResponse(BaseModel):
    id: str
    name: str
    jira_project_key: str
    repo_url: str
    context: str
    current_ceremony: Ceremony
    current_sprint: str | None

    @classmethod
    def from_project(cls, project: Project) -> "ProjectResponse":
        return cls(**project)
