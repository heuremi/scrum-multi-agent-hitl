import json
from dataclasses import replace

import pytest

from agent_flow.domain.survey import InvalidQuestionnaire, Option, QuestionType, SurveyFlow, SurveyQuestion
from agent_flow.infrastructure.survey.json_questionnaires import JsonQuestionnaires, parse_questionnaires

LIKERT = QuestionType.LIKERT
OPEN = QuestionType.OPEN
MULTIPLE = QuestionType.MULTIPLE
SCALE = ["Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo"]
INSTRUCTION = "Responde pensando en lo que propuso el PO-IA, no en la versión final que quedó después de tus cambios."


def flow(questions=None, scale=None):
    return {
        "scale": SCALE if scale is None else scale,
        "questions": [{"id": "useful", "type": "likert", "text": "El agente me fue útil"}] if questions is None else questions,
    }


def valid(**flows):
    """The three flows, with the ones given replacing the default."""
    return {"development": flow(), "sprint_planning": flow(), "user_stories": flow(), **flows}


def likert(question_id, text, **fields):
    return SurveyQuestion(question_id, LIKERT, text, True, **fields)


def open_question(question_id, text):
    return SurveyQuestion(question_id, OPEN, text, False)


def under(section, *questions):
    """The questions with the title of their section."""
    return [replace(question, section=section) for question in questions]


B1 = SurveyQuestion(
    "b1",
    MULTIPLE,
    "¿Cómo verificaste lo que propuso el PO-IA? (marca todas las que apliquen)",
    True,
    options=(
        Option("knowledge", "Lo comparé con lo que sé del producto o del dominio"),
        Option("reasoning", "Razoné si era lógico y consistente"),
        Option("context", "Lo revisé historia por historia contra el contexto y mis respuestas"),
        Option("team", "Lo consulté con mi equipo"),
        Option("none", "No lo verifiqué"),
        Option("other", "Otro"),
    ),
)
B2 = open_question("b2", "¿Hubo un momento en que tuviste que contradecir o corregir al PO-IA? ¿Qué conocimiento usaste?")
B3 = open_question("b3", "¿Habrías podido hacer esto sin el PO-IA? ¿Qué te habría costado más?")
B4 = likert(
    "b4",
    "¿Cuánto usaste otras herramientas de IA (ChatGPT, Copilot, etc.), además del PO-IA, en esta fase?",
    scale=(
        "No las usé",
        "Las usé y no me sirvieron nada",
        "Las usé y me sirvieron poco",
        "Las usé y me sirvieron bastante",
        "Las usé y me sirvieron mucho",
    ),
    scale_start=0,
)


def asked(survey_flow, instruction):
    questionnaire = JsonQuestionnaires().get(survey_flow)
    assert questionnaire.scale == tuple(SCALE)
    assert questionnaire.instruction == instruction
    return list(questionnaire.questions)


def test_the_repository_file_asks_questionnaire_1_after_the_stories():
    assert asked(SurveyFlow.USER_STORIES, INSTRUCTION) == [
        *under(
            "Historias propuestas",
            likert("i1", "Las historias que propuso el PO-IA eran fáciles de entender."),
            likert("i2", "Cada historia dejaba claro el rol, lo que necesitaba y para qué."),
            likert("i3", "Las historias tenían un tamaño adecuado para un sprint."),
            likert("i4", "Las historias describían necesidades, sin imponer cómo implementarlas."),
            likert("i5", "Las historias se podían desarrollar sin depender unas de otras."),
            likert("i6", "Mi equipo podría estimar el esfuerzo de las historias propuestas."),
            likert("i7", "Las historias eran técnicamente realizables por mi equipo."),
            likert("i8", "Las historias se limitaron a lo que estaba en el contexto y en mis respuestas."),
            likert("i9", "Las historias que propuso el PO-IA eran coherentes con el Product Goal."),
        ),
        *under(
            "Criterios de aceptación",
            likert("i10", "Los criterios de aceptación permitían verificar si cada historia estaba terminada."),
            likert("i11", "Los criterios se podían interpretar de una sola forma."),
        ),
        *under(
            "Preguntas y refinamiento",
            likert(
                "i13",
                "La mayoría de las preguntas del PO-IA aclaró algo que las historias necesitaban.",
                not_applicable=True,
            ),
            likert("i14", "Las preguntas del PO-IA eran claras.", not_applicable=True),
            likert(
                "i15",
                "Cuando pedí cambios, el PO-IA los incorporó sin cambiar la intención de la historia.",
                not_applicable=True,
            ),
        ),
        *under(
            "Conformidad global",
            likert("i16", "En general, estoy conforme con las historias que propuso el PO-IA."),
            open_question("change", "¿Qué cambiarías de lo que propuso el PO-IA?"),
        ),
        *under("Bitácora", B1, B2, B3, B4),
    ]


def test_the_repository_file_asks_questionnaire_2_after_the_sprint_planning():
    assert asked(SurveyFlow.SPRINT_PLANNING, INSTRUCTION) == [
        likert("s1", "El objetivo de sprint que propuso el PO-IA era claro."),
        likert("s2", "El objetivo describía un resultado valioso para los usuarios, no una lista de historias."),
        likert("s3", "El objetivo era alcanzable con la capacidad de mi equipo."),
        likert("s4", "Las historias candidatas que propuso el PO-IA servían al objetivo."),
        likert("s5", "Las historias candidatas respetaban la prioridad del backlog."),
        likert("s7", "Cuando di feedback, el PO-IA lo incorporó en su nueva propuesta.", not_applicable=True),
        likert("s8", "En general, estoy conforme con el objetivo y las historias que propuso el PO-IA."),
        open_question("change", "¿Qué cambiarías del objetivo o de las historias candidatas?"),
        *under("Bitácora", B1, B2, B3, B4),
    ]


def test_the_repository_file_still_asks_the_mockup_statements_after_a_development():
    assert asked(SurveyFlow.DEVELOPMENT, None) == [
        likert("session", "La sesión fue buena"),
        likert("useful", "El agente me fue útil"),
        likert("trust", "Confío en el trabajo del agente"),
    ]


def test_reads_the_instruction_of_a_questionnaire():
    parsed = parse_questionnaires(valid(development={**flow(), "instruction": "Piensa en la propuesta"}))

    assert parsed[SurveyFlow.DEVELOPMENT].instruction == "Piensa en la propuesta"
    assert parsed[SurveyFlow.USER_STORIES].instruction is None


def test_reads_the_new_fields_of_the_questions():
    questions = [
        {"id": "asked", "type": "likert", "text": "¿Claras?", "not_applicable": True},
        {"id": "use", "type": "likert", "text": "¿Cuánto?", "scale": ["Nada", "Poco", "Mucho"], "scale_start": 0},
        {"id": "from_one", "type": "likert", "text": "¿Cuánto?", "scale": ["Poco", "Mucho"]},
        {
            "id": "how",
            "type": "multiple",
            "text": "¿Cómo?",
            "options": [{"id": "team", "text": "Con mi equipo"}, {"id": "other", "text": "Otro"}],
        },
    ]

    parsed = parse_questionnaires(valid(development=flow(questions)))

    assert list(parsed[SurveyFlow.DEVELOPMENT].questions) == [
        likert("asked", "¿Claras?", not_applicable=True),
        likert("use", "¿Cuánto?", scale=("Nada", "Poco", "Mucho"), scale_start=0),
        likert("from_one", "¿Cuánto?", scale=("Poco", "Mucho")),
        SurveyQuestion(
            "how", MULTIPLE, "¿Cómo?", True, options=(Option("team", "Con mi equipo"), Option("other", "Otro"))
        ),
    ]


def test_reads_the_section_of_the_questions():
    questions = [
        {"id": "a", "type": "likert", "text": "¿A?", "section": "Historias"},
        {"id": "b", "type": "open", "text": "¿B?", "section": "Historias"},
        {"id": "c", "type": "likert", "text": "¿C?"},
    ]

    parsed = parse_questionnaires(valid(development=flow(questions)))

    assert [question.section for question in parsed[SurveyFlow.DEVELOPMENT].questions] == ["Historias", "Historias", None]


TWO_OPTIONS = [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}]


@pytest.mark.parametrize(
    "question",
    [
        {"id": "x", "type": "likert", "text": "t", "not_applicable": "yes"},
        {"id": "x", "type": "open", "text": "t", "not_applicable": True},
        {"id": "x", "type": "likert", "text": "t", "scale": "a"},
        {"id": "x", "type": "likert", "text": "t", "scale": ["a", 1]},
        {"id": "x", "type": "likert", "text": "t", "scale": ["a"]},
        {"id": "x", "type": "open", "text": "t", "scale": ["a", "b"]},
        {"id": "x", "type": "likert", "text": "t", "scale": ["a", "b"], "scale_start": "0"},
        {"id": "x", "type": "likert", "text": "t", "scale": ["a", "b"], "scale_start": True},
        {"id": "x", "type": "likert", "text": "t", "scale_start": 0},
        {"id": "x", "type": "likert", "text": "t", "options": TWO_OPTIONS},
        {"id": "x", "type": "multiple", "text": "t"},
        {"id": "x", "type": "multiple", "text": "t", "options": ["a", "b"]},
        {"id": "x", "type": "multiple", "text": "t", "options": [{"id": "a", "text": "A"}]},
        {"id": "x", "type": "multiple", "text": "t", "options": [{"id": "a", "text": "A", "extra": 1}, {"id": "b", "text": "B"}]},
        {"id": "x", "type": "multiple", "text": "t", "options": [{"id": "a"}, {"id": "b", "text": "B"}]},
        {"id": "x", "type": "multiple", "text": "t", "options": TWO_OPTIONS, "required": True},
        {"id": "x", "type": "likert", "text": "t", "section": 5},
        {"id": "x", "type": "likert", "text": "t", "section": "  "},
    ],
)
def test_rejects_wrong_new_fields_naming_the_question(question):
    with pytest.raises(InvalidQuestionnaire, match=r"^development: .*\bx\b"):
        parse_questionnaires(valid(development=flow([question])))


@pytest.mark.parametrize("instruction", [5, "  "])
def test_rejects_a_wrong_instruction(instruction):
    with pytest.raises(InvalidQuestionnaire, match="^development: .*instruction"):
        parse_questionnaires(valid(development={**flow(), "instruction": instruction}))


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
