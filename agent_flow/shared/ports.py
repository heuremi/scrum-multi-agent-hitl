from typing import Protocol


class ChatModel(Protocol):
    def ask(self, system: str, user: str) -> str: ...


class CodeRunner(Protocol):
    def run(self, agent: str, message: str, timeout: int) -> tuple[bool, str]: ...
