import json

from agent_flow.domain.planning import Planning
from agent_flow.infrastructure.repository.postgres.sprint import as_row, to_planning

LANGUAGE = {
    "header": "Language",
    "question": "Which language?",
    "multi_select": False,
    "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}],
}


def stored(row):
    """What Postgres gives back: the jsonb column as plain JSON."""
    return {**row, "questions": json.loads(json.dumps(row["questions"].obj))}


def test_a_planning_comes_back_the_same_from_its_row():
    planning = Planning("p1", 1, "m", 20, 2)
    planning.wait_for_answer("The Developer needs your answers to estimate the candidate stories.", [LANGUAGE])
    assert to_planning(stored(as_row(planning))) == planning
