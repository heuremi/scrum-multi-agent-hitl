import json
from datetime import UTC, datetime

from agent_flow.domain.survey import NOT_APPLICABLE, Answer, Moment, Option, QuestionType, SurveyFlow, SurveyResponse
from agent_flow.infrastructure.repository.postgres.survey import as_row, to_response

SCALE = ("Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo")
OPTIONS = (Option("knowledge", "Lo comparé"), Option("team", "Lo consulté"), Option("other", "Otro"))


def stored(row):
    """What Postgres gives back: the jsonb columns as plain JSON."""
    return {**row, "scale": json.loads(json.dumps(row["scale"].obj)), "answers": json.loads(json.dumps(row["answers"].obj))}


def test_a_response_comes_back_the_same_from_its_row():
    response = SurveyResponse(
        flow=SurveyFlow.SPRINT_PLANNING,
        session_id="p1",
        key="2",
        moment=Moment.END,
        answers=(
            Answer("useful", QuestionType.LIKERT, "El agente me fue útil", 4),
            Answer("change", QuestionType.OPEN, "¿Qué cambiarías de la sesión?", "Más contexto"),
            Answer("other", QuestionType.OPEN, "¿Algo más?", None),
            Answer("asked", QuestionType.LIKERT, "Las preguntas eran claras.", NOT_APPLICABLE),
            Answer("use", QuestionType.LIKERT, "¿Cuánto?", 0, scale=("Nada", "Poco", "Mucho"), scale_start=0),
            Answer("how", QuestionType.MULTIPLE, "¿Cómo?", ("knowledge", "team"), options=OPTIONS),
        ),
        scale=SCALE,
        machine="m1",
        at=datetime(2026, 12, 2, 12, tzinfo=UTC),
    )

    assert to_response(stored(as_row(response))) == response


def test_a_response_stored_before_the_new_fields_is_still_read():
    row = {
        "session_id": "p1",
        "moment": "end",
        "flow": "sprint_planning",
        "key": "2",
        "scale": list(SCALE),
        "answers": [
            {"id": "useful", "type": "likert", "text": "El agente me fue útil", "answer": 4},
            {"id": "change", "type": "open", "text": "¿Qué cambiarías de la sesión?", "answer": None},
        ],
        "machine": "m1",
        "created_at": datetime(2026, 12, 2, 12, tzinfo=UTC),
    }

    assert to_response(row).answers == (
        Answer("useful", QuestionType.LIKERT, "El agente me fue útil", 4),
        Answer("change", QuestionType.OPEN, "¿Qué cambiarías de la sesión?", None),
    )


def test_a_row_only_keeps_the_scale_and_the_options_of_the_answers_that_have_them():
    response = SurveyResponse(
        flow=SurveyFlow.SPRINT_PLANNING,
        session_id="p1",
        key="2",
        moment=Moment.END,
        answers=(
            Answer("useful", QuestionType.LIKERT, "El agente me fue útil", 4),
            Answer("use", QuestionType.LIKERT, "¿Cuánto?", 0, scale=("Nada", "Poco"), scale_start=0),
            Answer("how", QuestionType.MULTIPLE, "¿Cómo?", ("team",), options=OPTIONS[:2]),
        ),
        scale=SCALE,
        machine="m1",
        at=datetime(2026, 12, 2, 12, tzinfo=UTC),
    )

    assert stored(as_row(response))["answers"] == [
        {"id": "useful", "type": "likert", "text": "El agente me fue útil", "answer": 4},
        {"id": "use", "type": "likert", "text": "¿Cuánto?", "answer": 0, "scale": ["Nada", "Poco"], "scale_start": 0},
        {
            "id": "how",
            "type": "multiple",
            "text": "¿Cómo?",
            "answer": ["team"],
            "options": [{"id": "knowledge", "text": "Lo comparé"}, {"id": "team", "text": "Lo consulté"}],
        },
    ]
