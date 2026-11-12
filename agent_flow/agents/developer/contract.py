from typing import Protocol


class Developer(Protocol):
    def plan(self, task, previous_plan="", feedback="", session=None) -> tuple[bool, str, str | None]: ...

    def code(self, task, plan, previous_output="", feedback="", session=None) -> tuple[bool, str, str | None]: ...
