from dataclasses import dataclass
from typing import Protocol, TypedDict


class ChatModel(Protocol):
    def ask(self, system: str, user: str) -> str: ...

class StoryTracker(Protocol):
    def create_story(self, summary: str, description: str) -> str: ...

class Usage(TypedDict):
    input_tokens: int  # without the tokens read from cache
    output_tokens: int
    reasoning_tokens: int
    cache_read_tokens: int


@dataclass(frozen=True)
class AgentResult:
    """What an agent returns."""

    success: bool
    output: str
    session: str | None = None
    model: str | None = None
    usage: Usage | None = None
