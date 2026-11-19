"""Read-only tools of the Product Owner agent.

The logic lives in plain functions, tested without a model. Each tool only takes
what it needs from runtime.context and calls one of them.
The model sees each tool's name, docstring and typed args, never the runtime.
"""

import re

from langchain.tools import ToolRuntime, tool

from agent_flow.domain.story import UserStory, format_story
from agent_flow.infrastructure.agents.product_owner.agent.context import PoContext

INTRODUCTION = "Introduction"


def split_sections(document: str) -> dict[str, str]:
    """Map each markdown heading to the text under it. Text before the first heading goes under 'Introduction'."""
    parts = re.split(r"^#+\s*(.+)$", document, flags=re.MULTILINE)
    sections = {INTRODUCTION: parts[0].strip()}
    sections.update({title.strip(): body.strip() for title, body in zip(parts[1::2], parts[2::2])})
    return {title: body for title, body in sections.items() if body}


def section_text(sections: dict[str, str], title: str) -> str:
    """The section's text. Titles match ignoring case and spaces; an unknown title lists the real ones."""
    for name, body in sections.items():
        if name == title.lower().strip():
            return body
    return f"No section called '{title}'. Sections: {', '.join(sections)}"


def format_stories(stories: list[UserStory]) -> str:
    """The stories as text, separated by a blank line, or a clear message when there are none."""
    return "\n\n".join(format_story(story) for story in stories) or "No approved stories yet."


@tool
def list_sections(runtime: ToolRuntime[PoContext]) -> str:
    """List the section titles of the project context. Call it first to know what to read."""
    return "\n".join(split_sections(runtime.context.document))


@tool(parse_docstring=True)
def read_section(title: str, runtime: ToolRuntime[PoContext]) -> str:
    """Read one section of the project context. Use its title as the story source.

    Args:
        title: The section title, as list_sections shows it.
    """
    return section_text(split_sections(runtime.context.document), title)


@tool
def list_approved_stories(runtime: ToolRuntime[PoContext]) -> str:
    """List the stories the human already approved. Check them so you never repeat one."""
    return format_stories(runtime.context.approved)
