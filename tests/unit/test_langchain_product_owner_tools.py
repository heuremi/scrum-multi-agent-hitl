from agent_flow.domain.story import new_story
from agent_flow.infrastructure.agents.product_owner.langchain.tools import (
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
    "source": "Teachers book rooms.",
    "open_questions": [],
}


def test_the_document_is_split_by_heading():
    assert split_sections(DOCUMENT) == {
        "Users": "- Teachers book rooms.",
        "Scope": "Only engineering rooms.",
    }


def test_text_before_the_first_heading_is_the_introduction():
    assert split_sections("Some notes.\n## Users\nTeachers.") == {"Introduction": "Some notes.", "Users": "Teachers."}


def test_a_repeated_title_gets_its_parent_in_front():
    document = "# Teachers\n## Rules\nBook a day before.\n# Students\n## Rules\nNo booking."

    assert split_sections(document) == {"Teachers > Rules": "Book a day before.", "Students > Rules": "No booking."}


def test_hashtags_and_code_blocks_are_not_headings():
    document = "## Notes\n#urgent\n```\n# a comment\n```"

    assert split_sections(document) == {"Notes": "#urgent\n```\n# a comment\n```"}


def test_a_repeated_nested_title_keeps_every_heading_above_it():
    document = "# Teachers\n## Rules\n### Examples\nOne.\n# Students\n## Rules\n### Examples\nTwo."

    assert split_sections(document) == {"Teachers > Rules > Examples": "One.", "Students > Rules > Examples": "Two."}


def test_titles_that_differ_only_in_case_are_both_readable():
    sections = split_sections("## Rules\nOne.\n## rules\nTwo.")

    assert [section_text(sections, title) for title in sections] == ["One.", "Two."]


def test_tilde_fences_and_titles_ending_in_hash():
    document = "## C#\n~~~\n# a comment\n~~~"

    assert split_sections(document) == {"C#": "~~~\n# a comment\n~~~"}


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
