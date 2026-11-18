from typing import Literal, TypedDict

SprintStatus = Literal["planned", "in_progress", "done"]

PLANNED: SprintStatus = "planned"
IN_PROGRESS: SprintStatus = "in_progress"
DONE: SprintStatus = "done"


class Sprint(TypedDict):
    id: str
    goal: str
    task_keys: list[str]
    status: SprintStatus
