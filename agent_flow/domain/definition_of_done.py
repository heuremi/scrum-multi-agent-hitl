"""The Definition of Done of the whole Scrum team, agents and humans: one markdown file that everyone follows."""

from pathlib import Path

DEFINITION_OF_DONE_FILE = Path(__file__).with_suffix(".md")


def load_definition_of_done() -> str:
    return DEFINITION_OF_DONE_FILE.read_text(encoding="utf-8")
