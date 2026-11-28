from dataclasses import dataclass
from typing import Literal, TypedDict


class Usage(TypedDict):
    input_tokens: int  # without the tokens read from cache
    output_tokens: int
    reasoning_tokens: int
    cache_read_tokens: int


@dataclass(frozen=True)
class AgentResult[T = str]:
    """What an agent returns: its output, the model and the tokens it used to get it.

    The Developer's output is its text (str); the Product Owner's is its validated answer.
    """

    success: bool
    output: T
    session: str | None = None
    model: str | None = None
    usage: Usage | None = None


@dataclass(frozen=True)
class AgentEvent:
    """Something the agent did while it worked: wrote a text, used a tool or hit an error."""

    kind: Literal["text", "tool", "error"]
    title: str
    detail: str = ""
