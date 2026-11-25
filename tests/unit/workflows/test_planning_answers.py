from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.answers import (
    NO_JSON,
    PUBLICATION_SHAPE,
    SELECTION_SHAPE,
    TASKS_SHAPE,
    read_publication,
    read_selection,
    read_tasks,
)


def test_reads_the_selection_and_the_notes_before_it():
    text = 'Questions: none.\n```json\n{"story_points": {"SCRUM-1": 3}, "selected": ["SCRUM-1"]}\n```'

    assert read_selection(text) == ({"story_points": {"SCRUM-1": 3.0}, "selected": ["SCRUM-1"]}, "Questions: none.", [])


def test_the_last_valid_block_wins():
    text = (
        '```json\n{"story_points": {"SCRUM-1": 1}, "selected": []}\n```\nI changed my mind.\n'
        '```json\n{"story_points": {"SCRUM-1": 5}, "selected": ["SCRUM-1"]}\n```'
    )

    selection, notes, _ = read_selection(text)

    assert selection["story_points"] == {"SCRUM-1": 5.0}
    assert notes.endswith("I changed my mind.")


def test_the_fence_tag_can_be_in_capitals():
    text = 'Use {id} in the URL.\n```JSON\n{"story_points": {"SCRUM-1": 3}, "selected": ["SCRUM-1"]}\n```'

    selection, notes, problems = read_selection(text)

    assert (selection["selected"], notes, problems) == (["SCRUM-1"], "Use {id} in the URL.", [])


def test_reads_json_without_a_fence():
    selection, notes, problems = read_selection('Here it is: {"story_points": {"SCRUM-1": 2}, "selected": ["SCRUM-1"]}')

    assert (selection["selected"], notes, problems) == (["SCRUM-1"], "Here it is:", [])


def test_an_answer_without_json_is_a_problem():
    assert read_selection("I think 3 points.") == (None, "I think 3 points.", [NO_JSON])


def test_a_selection_with_the_wrong_shape_is_a_problem():
    assert read_selection('```json\n{"story_points": {"SCRUM-1": "three"}, "selected": ["SCRUM-1"]}\n```')[2] == [
        SELECTION_SHAPE
    ]
    assert read_selection('```json\n{"points": {}}\n```')[2] == [SELECTION_SHAPE]


def test_reads_the_tasks():
    text = '```json\n{"tasks": [{"summary": " Form ", "acceptance_criteria": ["Shows fields"], "hours": 4}]}\n```'

    assert read_tasks(text) == (
        [{"summary": "Form", "description": "", "acceptance_criteria": ["Shows fields"], "hours": 4.0}],
        "",
        [],
    )


def test_tasks_with_the_wrong_shape_are_a_problem():
    assert read_tasks('```json\n{"tasks": [{"summary": "Form", "acceptance_criteria": []}]}\n```')[2] == [TASKS_SHAPE]
    assert read_tasks('```json\n{"tasks": "Form"}\n```')[2] == [TASKS_SHAPE]
    assert read_tasks("No tasks.")[2] == [NO_JSON]


def test_reads_the_publication_and_the_notes_before_it():
    text = 'I could not set the estimate of SCRUM-11.\n```json\n{"sprint_id": 42, "stories": {"SCRUM-1": [" SCRUM-10 ", "SCRUM-11"]}}\n```'

    assert read_publication(text) == (
        {"sprint_id": "42", "stories": {"SCRUM-1": ["SCRUM-10", "SCRUM-11"]}},
        "I could not set the estimate of SCRUM-11.",
        [],
    )


def test_a_publication_with_the_wrong_shape_is_a_problem():
    assert read_publication('```json\n{"sprint_id": "", "stories": {}}\n```')[2] == [PUBLICATION_SHAPE]
    assert read_publication('```json\n{"sprint_id": "42", "stories": {"SCRUM-1": "SCRUM-10"}}\n```')[2] == [PUBLICATION_SHAPE]
    assert read_publication('```json\n{"sprint_id": true, "stories": {}}\n```')[2] == [PUBLICATION_SHAPE]
    assert read_publication("I published everything.")[2] == [NO_JSON]
