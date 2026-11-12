from typing import Protocol


class ChatModel(Protocol):
    def ask(self, system: str, user: str) -> str: ...
