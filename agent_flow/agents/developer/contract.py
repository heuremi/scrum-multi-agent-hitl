from typing import Protocol


class Developer(Protocol):
    def plan(self, task, feedback="", session=None) -> tuple[bool, str, str | None]: ...

    def code(self, task, feedback="", session=None) -> tuple[bool, str, str | None]: ...
