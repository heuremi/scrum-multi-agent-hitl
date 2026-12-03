from datetime import UTC, datetime

import pytest

from agent_flow.domain.survey import Answer, Moment, QuestionType, SurveyAlreadyAnswered, SurveyFlow, SurveyResponse
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository

SCALE = ("Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo")


def response(session_id="d1", moment=Moment.END):
    return SurveyResponse(
        flow=SurveyFlow.DEVELOPMENT,
        session_id=session_id,
        key="SCRUM-1",
        moment=moment,
        answers=(
            Answer("useful", QuestionType.LIKERT, "El agente me fue útil", 4),
            Answer("change", QuestionType.OPEN, "¿Qué cambiarías de la sesión?", None),
        ),
        scale=SCALE,
        machine="m1",
        at=datetime(2026, 12, 2, 12, tzinfo=UTC),
    )


def test_a_session_without_responses_has_none():
    assert MemorySurveyRepository().of_session("d1") == []


def test_keeps_each_session_apart():
    responses = MemorySurveyRepository()
    responses.add(response("d1"))
    responses.add(response("d2"))

    assert responses.of_session("d1") == [response("d1")]
    assert responses.of_session("d2") == [response("d2")]


def test_rejects_a_second_response_at_the_same_moment():
    responses = MemorySurveyRepository()
    responses.add(response("d1"))

    with pytest.raises(SurveyAlreadyAnswered):
        responses.add(response("d1"))

    assert responses.of_session("d1") == [response("d1")]
