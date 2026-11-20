"""Read-only tools of the Product Owner agent.

The logic lives in plain functions, tested without a model. Each tool only takes
what it needs from runtime.context and calls one of them.
The model sees each tool's name, docstring and typed args, never the runtime.
"""

import re
from collections import Counter

from langchain.tools import ToolRuntime, tool

from agent_flow.domain.story import UserStory, format_story
from agent_flow.infrastructure.agents.product_owner.langchain.context import PoContext

INTRODUCTION = "Introduction"
# 1 to 6 '#' and a space: '#hashtag' is not a heading. Closing '#' need a space before them ('## C#' stays 'C#').
HEADING = re.compile(r"^(#{1,6})\s+(.+?)(?:\s+#+)?\s*$")
CODE_FENCES = ("```", "~~~")


def split_sections(document: str) -> dict[str, str]:
    """Map each markdown heading to the text under it, without losing any text.

    Text before the first heading goes under 'Introduction'. Lines inside code blocks are never headings.
    Headings with no text of their own are left out, but their title still names their subsections.
    """
    found = []  # (title, titles of the headings above it, text) in document order
    open_headings = []  # (level, title) of the headings above the current line
    title, parents, lines, fence = INTRODUCTION, "", [], None
    for line in document.splitlines():
        stripped = line.lstrip()
        if fence is None and stripped.startswith(CODE_FENCES):
            fence = stripped[:3]
        elif fence is not None and stripped.startswith(fence):
            fence = None
        heading = None if fence else HEADING.match(line)
        if heading is None:
            lines.append(line)
            continue
        found.append((title, parents, "\n".join(lines).strip()))
        level, title = len(heading.group(1)), heading.group(2).strip()
        open_headings = [(lvl, name) for lvl, name in open_headings if lvl < level]
        parents = " > ".join(name for _, name in open_headings)
        open_headings.append((level, title))
        lines = []
    found.append((title, parents, "\n".join(lines).strip()))
    return unique_titles([section for section in found if section[2]])


def unique_titles(found: list[tuple[str, str, str]]) -> dict[str, str]:
    """A repeated title gets the headings above it in front ('Students > Rules'), and a number if it is
    still repeated. Titles are compared ignoring case, as section_text reads them."""
    repeated = Counter(title.casefold() for title, _, _ in found)
    sections = {}
    for title, parents, text in found:
        name = f"{parents} > {title}" if repeated[title.casefold()] > 1 and parents else title
        unique, number = name, 2
        while unique.casefold() in {taken.casefold() for taken in sections}:
            unique, number = f"{name} ({number})", number + 1
        sections[unique] = text
    return sections


def section_text(sections: dict[str, str], title: str) -> str:
    """The section's text. Titles match ignoring case and spaces; an unknown title lists the real ones."""
    for name, body in sections.items():
        if name.lower() == title.lower().strip():
            return body
    return f"No section called '{title}'. Sections: {', '.join(sections)}"


def format_stories(stories: list[UserStory]) -> str:
    """The stories as text, separated by a blank line, or a clear message when there are none."""
    return "\n\n".join(format_story(story) for story in stories) or "No approved stories yet."


@tool
def list_sections(runtime: ToolRuntime[PoContext]) -> str:
    """List the section titles of the project context. Call it first to know what to read."""
    return "\n".join(split_sections(runtime.context.document)) or "The context is empty."


@tool(parse_docstring=True)
def read_section(title: str, runtime: ToolRuntime[PoContext]) -> str:
    """Read one section of the project context.

    Args:
        title: The section title, as list_sections shows it.
    """
    return section_text(split_sections(runtime.context.document), title)


@tool
def list_approved_stories(runtime: ToolRuntime[PoContext]) -> str:
    """List the stories the human already approved. Check them so you never repeat one."""
    return format_stories(runtime.context.approved)
