import json
from datetime import UTC, datetime

from agent_flow.domain.survey import Answer, Moment, QuestionType, SurveyFlow, SurveyResponse
from agent_flow.infrastructure.repository.postgres.survey import as_row, to_response

SCALE = ("Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo")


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
        ),
        scale=SCALE,
        machine="m1",
        at=datetime(2026, 12, 2, 12, tzinfo=UTC),
    )

    assert to_response(stored(as_row(response))) == response
