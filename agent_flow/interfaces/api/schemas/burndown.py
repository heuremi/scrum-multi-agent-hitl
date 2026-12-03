from datetime import date

from pydantic import BaseModel, ConfigDict


class BurndownDayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    ideal: float
    remaining: float | None


class SprintBurndownResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start: date
    end: date
    total_hours: float
    tasks: int
    completed_tasks: int
    completion_rate: float | None
    burndown: list[BurndownDayResponse]
