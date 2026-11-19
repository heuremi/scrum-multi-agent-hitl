from agent_flow.domain.story import new_story
from agent_flow.infrastructure.agents.product_owner.agent.tools import (
    format_stories,
    read_section,
    section_text,
    split_sections,
)

DOCUMENT = """# Room booking

## Users
- Teachers book rooms.

## Scope
Only engineering rooms.
"""

DRAFT = {
    "as_a": "teacher",
    "i_want": "to book a room",
    "so_that": "I teach my class",
    "acceptance_criteria": ["The room is booked"],
    "source": "Users",
    "open_questions": [],
}


def test_the_document_is_split_by_heading():
    assert split_sections(DOCUMENT) == {
        "Users": "- Teachers book rooms.",
        "Scope": "Only engineering rooms.",
    }


def test_text_before_the_first_heading_is_the_introduction():
    assert split_sections("Some notes.\n## Users\nTeachers.") == {"Introduction": "Some notes.", "Users": "Teachers."}


def test_a_section_is_found_ignoring_case_and_spaces():
    assert section_text(split_sections(DOCUMENT), "  scope ") == "Only engineering rooms."


def test_an_unknown_section_lists_the_real_ones():
    assert section_text(split_sections(DOCUMENT), "Goals") == "No section called 'Goals'. Sections: Users, Scope"


def test_stories_are_separated_by_a_blank_line():
    text = format_stories([new_story(1, DRAFT), new_story(2, DRAFT)])

    assert "[US-1]" in text
    assert "\n\n[US-2]" in text


def test_no_stories_gives_a_clear_message():
    assert format_stories([]) == "No approved stories yet."


def test_the_model_only_sees_the_tool_args():
    """runtime is filled by the agent, so it is hidden from the model."""
    schema = read_section.tool_call_schema.model_json_schema()

    assert list(schema["properties"]) == ["title"]
    assert schema["properties"]["title"]["description"] == "The section title, as list_sections shows it."
