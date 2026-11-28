from agent_flow.domain.development import DevelopmentEvent, EventKind
from agent_flow.infrastructure.agents.developer.opencode.events import MAX_DETAIL, to_development_event


def test_a_text_is_shown_with_its_first_line_as_title():
    event = to_development_event({"type": "text", "part": {"text": "The plan:\n1. Add the test."}})

    assert event == DevelopmentEvent(EventKind.TEXT, "The plan:", "The plan:\n1. Add the test.")


def test_a_tool_shows_its_main_input_and_its_output():
    part = {"tool": "bash", "state": {"status": "completed", "input": {"command": "pytest -q"}, "output": "3 passed"}}

    assert to_development_event({"type": "tool_use", "part": part}) == DevelopmentEvent(EventKind.TOOL, "bash: pytest -q", "3 passed")


def test_a_read_as_opencode_writes_it_is_shown_without_windows_line_ends():
    part = {
        "tool": "read",
        "state": {
            "status": "completed",
            "input": {"path": "hello.txt"},
            "output": "Read file hello.txt, lines 1-1\n1: Hello.\r",
            "title": "read",
        },
    }

    event = to_development_event({"type": "tool_use", "part": part})

    assert event == DevelopmentEvent(EventKind.TOOL, "read: hello.txt", "Read file hello.txt, lines 1-1\n1: Hello.")


def test_a_failed_tool_shows_its_error():
    part = {"tool": "edit", "state": {"status": "error", "input": {"filePath": "a.py"}, "error": "File not found"}}

    assert to_development_event({"type": "tool_use", "part": part}) == DevelopmentEvent(EventKind.TOOL, "edit: a.py (failed)", "File not found")


def test_an_error_shows_its_message():
    event = to_development_event({"type": "error", "error": {"name": "APIError", "message": "Rate limit"}})

    assert event == DevelopmentEvent(EventKind.ERROR, "Rate limit", "Rate limit")


def test_steps_and_empty_texts_are_not_shown():
    assert to_development_event({"type": "step_start", "part": {}}) is None
    assert to_development_event({"type": "step_finish", "part": {"tokens": {}}}) is None
    assert to_development_event({"type": "text", "part": {"text": "  "}}) is None


def test_a_long_output_is_shortened():
    part = {"tool": "bash", "state": {"status": "completed", "input": {"command": "yes"}, "output": "y\n" * 5000}}

    event = to_development_event({"type": "tool_use", "part": part})

    assert len(event.detail) == MAX_DETAIL
    assert event.detail.endswith("…")
