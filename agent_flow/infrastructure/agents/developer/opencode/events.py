from agent_flow.domain.development import DevelopmentEvent, EventKind

MAX_TITLE = 120
MAX_DETAIL = 2000
# The tool input that says best what the tool did, in order of preference.
MAIN_INPUTS = ("command", "filePath", "path", "pattern", "url", "query", "description")


def to_development_event(event: dict) -> DevelopmentEvent | None:
    """The event to show for one line of `opencode run --format json`; None for the ones not shown."""
    part = event.get("part") or {}
    match event.get("type"):
        case "text":
            text = (part.get("text") or "").strip()
            return DevelopmentEvent(EventKind.TEXT, first_line(text), detail(text)) if text else None
        case "tool_use":
            return tool_event(part)
        case "error":
            message = error_message(event.get("error"))
            return DevelopmentEvent(EventKind.ERROR, first_line(message), detail(message))
    return None


def tool_event(part: dict) -> DevelopmentEvent:
    state = part.get("state") or {}
    name = part.get("tool") or "tool"
    target = main_input(state.get("input") or {})
    title = f"{name}: {target}" if target else name
    if state.get("status") == "error":
        return DevelopmentEvent(EventKind.TOOL, first_line(f"{title} (failed)"), detail(str(state.get("error") or "")))
    return DevelopmentEvent(EventKind.TOOL, first_line(title), detail(str(state.get("output") or "")))


def main_input(tool_input: dict) -> str:
    for name in MAIN_INPUTS:
        if isinstance(tool_input.get(name), str):
            return tool_input[name]
    return ""


def error_message(error) -> str:
    """The same message the runner keeps as the output of a failed run."""
    return str(error.get("message", error) if isinstance(error, dict) else error)


def first_line(text: str) -> str:
    return shorten(text.strip().split("\n", 1)[0].strip(), MAX_TITLE)


def detail(text: str) -> str:
    return shorten(text.replace("\r", "").strip(), MAX_DETAIL)


def shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
