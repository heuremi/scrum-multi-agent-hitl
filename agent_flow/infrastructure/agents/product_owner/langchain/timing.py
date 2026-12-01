"""How long the Product Owner works in a run, without the time it waits for the human.

A run that asks the human pauses inside a tool and resumes later, maybe in another process, so the
time of the whole call would include the wait. Instead, each model and tool call is stamped with when
it started and how long it took; the stamps are saved with the messages, so they survive the pause.
"""

import time
from datetime import datetime, timezone

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

STARTED_AT = "started_at"
DURATION_S = "duration_s"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def stamp(message: BaseMessage, started_at: str, start: float) -> None:
    message.response_metadata = {
        **message.response_metadata,
        STARTED_AT: started_at,
        DURATION_S: round(time.perf_counter() - start, 3),
    }


class Timing(AgentMiddleware):
    """Stamps each model answer and each tool result with when its call started and how long it took."""

    def wrap_model_call(self, request, handler):
        started_at, start = utc_now(), time.perf_counter()
        response = handler(request)
        for message in response.result:
            if isinstance(message, AIMessage):
                stamp(message, started_at, start)
        return response

    def wrap_tool_call(self, request, handler):
        started_at, start = utc_now(), time.perf_counter()
        result = handler(request)
        if isinstance(result, ToolMessage):
            stamp(result, started_at, start)
        return result


def read_time(messages) -> tuple[str | None, float | None]:
    """When the run started and how long its model and tool calls took, or (None, None) without stamps."""
    stamps = [message.response_metadata for message in messages if DURATION_S in message.response_metadata]
    if not stamps:
        return None, None
    return stamps[0][STARTED_AT], round(sum(item[DURATION_S] for item in stamps), 3)
