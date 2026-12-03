import json

import pytest

from agent_flow.domain.survey import InvalidQuestionnaire, QuestionType, SurveyFlow
from agent_flow.infrastructure.survey.json_questionnaires import JsonQuestionnaires, parse_questionnaires

LIKERT = QuestionType.LIKERT
SCALE = ["Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo"]


def flow(questions=None, scale=None):
    return {
        "scale": SCALE if scale is None else scale,
        "questions": [{"id": "useful", "type": "likert", "text": "El agente me fue útil"}] if questions is None else questions,
    }


def valid(**flows):
    """The three flows, with the ones given replacing the default."""
    return {"development": flow(), "sprint_planning": flow(), "user_stories": flow(), **flows}


def test_the_repository_file_asks_the_mockup_statements_in_every_flow():
    questionnaires = JsonQuestionnaires()

    for survey_flow in SurveyFlow:
        questionnaire = questionnaires.get(survey_flow)
        assert questionnaire.scale == tuple(SCALE)
        assert [(q.id, q.type, q.text, q.required) for q in questionnaire.questions] == [
            ("session", LIKERT, "La sesión fue buena", True),
            ("useful", LIKERT, "El agente me fue útil", True),
            ("trust", LIKERT, "Confío en el trabajo del agente", True),
        ]


def test_open_questions_are_optional_unless_required():
    questions = [
        {"id": "a", "type": "open", "text": "¿A?"},
        {"id": "b", "type": "open", "text": "¿B?", "required": True},
    ]

    parsed = parse_questionnaires(valid(development=flow(questions)))

    assert [(q.id, q.type, q.required) for q in parsed[SurveyFlow.DEVELOPMENT].questions] == [
        ("a", QuestionType.OPEN, False),
        ("b", QuestionType.OPEN, True),
    ]


@pytest.mark.parametrize(
    "data, message",
    [
        ({"development": flow(), "sprint_planning": flow()}, "Missing flows: user_stories"),
        (valid(retro=flow()), "Unknown flows: retro"),
        ([], "an object"),
    ],
)
def test_rejects_missing_and_unknown_flows(data, message):
    with pytest.raises(InvalidQuestionnaire, match=message):
        parse_questionnaires(data)


@pytest.mark.parametrize(
    "development",
    [
        [],
        flow(scale="Muy de acuerdo"),
        flow(scale=["Sí", 2]),
        flow(questions={"id": "useful"}),
        flow(questions=["useful"]),
        flow(questions=[{"id": "useful", "type": "likert"}]),
        flow(questions=[{"id": "useful", "type": "choice", "text": "¿Útil?"}]),
        flow(questions=[{"id": "useful", "type": "likert", "text": "¿Útil?", "required": True}]),
        flow(questions=[{"id": "change", "type": "open", "text": "¿Cambios?", "required": "yes"}]),
        flow(questions=[{"id": "change", "type": "open", "text": "¿Cambios?", "requried": True}]),
        {**flow(), "statements": []},
    ],
)
def test_rejects_bad_shapes(development):
    with pytest.raises(InvalidQuestionnaire, match="^development:"):
        parse_questionnaires(valid(development=development))


def test_domain_rule_errors_name_the_flow():
    repeated = [{"id": "useful", "type": "likert", "text": "A"}, {"id": "useful", "type": "likert", "text": "B"}]

    with pytest.raises(InvalidQuestionnaire, match="^sprint_planning:"):
        parse_questionnaires(valid(sprint_planning=flow(repeated)))


def test_a_file_that_is_not_json_is_rejected(tmp_path):
    path = tmp_path / "q.json"
    path.write_text("{", encoding="utf-8")

    with pytest.raises(InvalidQuestionnaire) as error:
        JsonQuestionnaires(path)

    assert str(path) in str(error.value)


def test_a_file_that_is_not_utf8_is_rejected(tmp_path):
    path = tmp_path / "q.json"
    path.write_text(json.dumps(valid(), ensure_ascii=False), encoding="latin-1")

    with pytest.raises(InvalidQuestionnaire) as error:
        JsonQuestionnaires(path)

    assert str(path) in str(error.value)


def test_a_missing_file_is_rejected(tmp_path):
    path = tmp_path / "missing.json"

    with pytest.raises(InvalidQuestionnaire) as error:
        JsonQuestionnaires(path)

    assert str(path) in str(error.value)


def test_a_content_error_names_the_file(tmp_path):
    path = tmp_path / "q.json"
    path.write_text(json.dumps({"development": flow()}), encoding="utf-8")

    with pytest.raises(InvalidQuestionnaire) as error:
        JsonQuestionnaires(path)

    assert str(path) in str(error.value)
    assert "Missing flows" in str(error.value)


@pytest.mark.parametrize(
    "text, repeated",
    [
        ('{"development": {}, "development": {}, "sprint_planning": {}, "user_stories": {}}', "development"),
        ('{"development": {"scale": [], "questions": [{"id": "a", "id": "b", "type": "open", "text": "¿A?"}]}}', "id"),
    ],
)
def test_a_repeated_key_is_rejected(tmp_path, text, repeated):
    path = tmp_path / "q.json"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(InvalidQuestionnaire) as error:
        JsonQuestionnaires(path)

    assert str(path) in str(error.value)
    assert f"the key {repeated} is repeated" in str(error.value).replace(str(path), "")


def test_a_file_saved_with_a_bom_loads(tmp_path):
    path = tmp_path / "q.json"
    path.write_text(json.dumps(valid(), ensure_ascii=False), encoding="utf-8-sig")

    questionnaire = JsonQuestionnaires(path).get(SurveyFlow.DEVELOPMENT)

    assert questionnaire.questions[0].text == "El agente me fue útil"
