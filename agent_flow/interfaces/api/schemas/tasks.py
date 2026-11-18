from pydantic import BaseModel


class TaskResponse(BaseModel):
    key: str
    summary: str
