import json

import pytest

from agent_flow.domain.survey import InvalidQuestionnaire, QuestionType, SurveyFlow
from agent_flow.infrastructure.survey.json_questionnaires import JsonQuestionnaires, parse_questionnaires

LIKERT = QuestionType.LIKERT
OPEN = QuestionType.OPEN
SCALE = ["Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo"]


def flow(questions=None, scale=None):
    return {
        "scale": SCALE if scale is None else scale,
        "questions": [{"id": "useful", "type": "likert", "text": "El agente me fue útil"}] if questions is None else questions,
    }


def valid(**flows):
    """The three flows, with the ones given replacing the default."""
    return {"development": flow(), "sprint_planning": flow(), "user_stories": flow(), **flows}


B2 = ("b2", OPEN, "¿Hubo un momento en que tuviste que contradecir o corregir al PO-IA? ¿Qué conocimiento usaste?", False)
B3 = ("b3", OPEN, "¿Habrías podido hacer esto sin el PO-IA? ¿Qué te habría costado más?", False)


def asked(survey_flow):
    questionnaire = JsonQuestionnaires().get(survey_flow)
    assert questionnaire.scale == tuple(SCALE)
    return [(q.id, q.type, q.text, q.required) for q in questionnaire.questions]


def test_the_repository_file_asks_questionnaire_1_after_the_stories():
    assert asked(SurveyFlow.USER_STORIES) == [
        ("i1", LIKERT, "Las historias que propuso el PO-IA eran fáciles de entender.", True),
        ("i2", LIKERT, "Cada historia dejaba claro el rol, lo que necesitaba y para qué.", True),
        ("i3", LIKERT, "Las historias tenían un tamaño adecuado para un sprint.", True),
        ("i4", LIKERT, "Las historias describían necesidades, sin imponer cómo implementarlas.", True),
        ("i5", LIKERT, "Las historias se podían desarrollar sin depender unas de otras.", True),
        ("i6", LIKERT, "Mi equipo podría estimar el esfuerzo de las historias propuestas.", True),
        ("i7", LIKERT, "Las historias eran técnicamente realizables por mi equipo.", True),
        ("i8", LIKERT, "Las historias se limitaron a lo que estaba en el contexto y en mis respuestas.", True),
        ("i9", LIKERT, "Las historias que propuso el PO-IA eran coherentes con el Product Goal.", True),
        ("i10", LIKERT, "Los criterios de aceptación permitían verificar si cada historia estaba terminada.", True),
        ("i11", LIKERT, "Los criterios se podían interpretar de una sola forma.", True),
        ("i16", LIKERT, "En general, estoy conforme con las historias que propuso el PO-IA.", True),
        ("change", OPEN, "¿Qué cambiarías de lo que propuso el PO-IA?", False),
        B2,
        B3,
    ]


def test_the_repository_file_asks_questionnaire_2_after_the_sprint_planning():
    assert asked(SurveyFlow.SPRINT_PLANNING) == [
        ("s1", LIKERT, "El objetivo de sprint que propuso el PO-IA era claro.", True),
        ("s2", LIKERT, "El objetivo describía un resultado valioso para los usuarios, no una lista de historias.", True),
        ("s3", LIKERT, "El objetivo era alcanzable con la capacidad de mi equipo.", True),
        ("s4", LIKERT, "Las historias candidatas que propuso el PO-IA servían al objetivo.", True),
        ("s5", LIKERT, "Las historias candidatas respetaban la prioridad del backlog.", True),
        ("s8", LIKERT, "En general, estoy conforme con el objetivo y las historias que propuso el PO-IA.", True),
        ("change", OPEN, "¿Qué cambiarías del objetivo o de las historias candidatas?", False),
        B2,
        B3,
    ]


def test_the_repository_file_still_asks_the_mockup_statements_after_a_development():
    assert asked(SurveyFlow.DEVELOPMENT) == [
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
