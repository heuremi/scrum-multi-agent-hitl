"""A small MCP server (stdio) whose ask_human tool only accepts the Developer's questions; the runner pauses the run."""

import os
from collections.abc import Callable
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from agent_flow.domain.question import MAX_QUESTIONS_PER_CALL
from agent_flow.infrastructure.agents.developer.opencode.ask_human import (
    ONE_CALL,
    QUESTIONS_LEFT_ENV,
    QUESTIONS_SENT,
    too_many,
)
from agent_flow.infrastructure.agents.human_questions import HumanQuestion

DESCRIPTION = (
    "Ask the human 1 to 4 questions at once, each with 2 to 4 likely answers as options."
    " The human answers in your next message: after calling this tool, end your turn."
)


def make_ask_human(questions_left: int) -> Callable[..., str]:
    asked = False

    def ask_human(
        questions: Annotated[list[HumanQuestion], Field(min_length=1, max_length=MAX_QUESTIONS_PER_CALL)],
    ) -> str:
        """Ask the human a few questions at once."""
        nonlocal asked
        if asked:
            return ONE_CALL
        if len(questions) > questions_left:
            return too_many(questions_left)
        asked = True
        return QUESTIONS_SENT

    return ask_human


def make_server(questions_left: int) -> MCPServer:
    server = MCPServer("human")
    if questions_left > 0:
        server.add_tool(make_ask_human(questions_left), name="ask_human", description=DESCRIPTION)
    return server


def main() -> None:
    make_server(int(os.environ.get(QUESTIONS_LEFT_ENV, "0"))).run()


if __name__ == "__main__":
    main()
