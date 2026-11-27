from agent_flow.domain.development import DevelopmentEvent, EventKind
from agent_flow.infrastructure.development_history.postgres import as_row


def test_a_row_drops_the_nul_characters_that_postgres_text_cannot_hold():
    row = as_row("dev-1", DevelopmentEvent(EventKind.TOOL, "read: a.bin", "ab\x00c"))

    assert row == {"development_id": "dev-1", "kind": "tool", "title": "read: a.bin", "detail": "abc"}
