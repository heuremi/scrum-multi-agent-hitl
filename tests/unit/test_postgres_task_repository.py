import json

from agent_flow.domain.development import Development, Stage
from agent_flow.infrastructure.repository.postgres.task import as_row, to_development

LANGUAGE = {
    "header": "Language",
    "question": "Which language?",
    "multi_select": False,
    "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}],
}


def stored(row):
    """What Postgres gives back: the jsonb column as plain JSON."""
    return {**row, "questions": json.loads(json.dumps(row["questions"].obj))}


def test_a_development_comes_back_the_same_from_its_row():
    development = Development("d1", "SCRUM-1", "m", stage=Stage.PLAN)
    development.wait_for_answer("The Developer needs your answers to go on.", [LANGUAGE])
    assert to_development(stored(as_row(development))) == development


def test_the_pull_request_of_a_development_comes_back_from_its_row():
    development = Development("d1", "SCRUM-1", "m", stage=Stage.PULL_REQUEST_REVIEW, pull_request="https://github.com/acme/app/pull/1")
    assert to_development(stored(as_row(development))) == development
