from dataclasses import dataclass, field
from typing import NotRequired, TypedDict


class Usage(TypedDict):
    """The tokens of an agent run; each one is counted in a single field, so they can be added up."""

    input_tokens: int  # without the tokens read from or written to the cache
    output_tokens: int  # without the reasoning tokens
    reasoning_tokens: int
    cache_read_tokens: int
    cache_write_tokens: NotRequired[int]


@dataclass(frozen=True)
class AgentResult[T]:
    """What an agent returns: its output, the model, the tokens it used to get it and the questions it asked the human.

    The Developer's output is its text (AgentResult[str]); the Product Owner's is its validated answer.
    """

    success: bool
    output: T
    session: str | None = None
    model: str | None = None
    usage: Usage | None = None
    questions: list[str] = field(default_factory=list)
