from dataclasses import dataclass, field
from typing import NotRequired, TypedDict

from agent_flow.domain.pull_request import PullRequestVerdict
from agent_flow.domain.question import AskedQuestion, Question


class Usage(TypedDict):
    """The tokens of an agent run; each one is counted in a single field, so they can be added up."""

    input_tokens: int  # without the tokens read from or written to the cache
    output_tokens: int  # without the reasoning tokens
    reasoning_tokens: int
    cache_read_tokens: int
    cache_write_tokens: NotRequired[int]



class CodeChanges(TypedDict):
    """The lines an agent wrote with its edit and write tools in one run, and how many of them it rewrote or discarded.

    A line is reworked when it is not in the diff of its file between the start and the end of the run.
    files_changed_by_commands counts the files of that diff that a command changed: the ones no tool wrote, whose lines
    are not counted, and the ones whose diff adds more lines than the tools wrote, whose rework may not show.
    """

    written_lines: int
    reworked_lines: int
    files_changed_by_commands: int


@dataclass(frozen=True)
class AgentResult[T]:
    """What an agent returns: its output, the model, the tokens it used to get it and the questions it asked the human.

    The Developer's output is its text (AgentResult[str]); the Product Owner's is its validated answer.
    questions are the Developer's doubts in its text; asked, the questions the Product Owner asked while it
    worked, with the answers. An agent that paused to ask gives started_at and duration_s itself,
    without the time it waited for the human; pending_questions are the ones it ended its run to wait for.
    pull_request is the address of the pull request a delivery opened; verdict is what a check of a pull request found.
    """

    success: bool
    output: T
    session: str | None = None
    model: str | None = None
    usage: Usage | None = None
    questions: list[str] = field(default_factory=list)
    changes: CodeChanges | None = None
    asked: list[AskedQuestion] = field(default_factory=list)
    started_at: str | None = None
    duration_s: float | None = None
    pending_questions: list[Question] = field(default_factory=list)
    pull_request: str | None = None
    verdict: PullRequestVerdict | None = None
