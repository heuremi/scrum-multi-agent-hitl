import pytest

from agent_flow.domain.survey import (
    Answer,
    InvalidQuestionnaire,
    InvalidSurveyAnswer,
    Questionnaire,
    QuestionType,
    SurveyQuestion,
)

LIKERT = QuestionType.LIKERT
OPEN = QuestionType.OPEN
SCALE = ("Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo")
LIKERT_USEFUL = SurveyQuestion("useful", LIKERT, "El agente me fue útil", True)
LIKERT_TRUST = SurveyQuestion("trust", LIKERT, "Confío en el trabajo del agente", True)
OPEN_CHANGE = SurveyQuestion("change", OPEN, "¿Qué cambiarías de la sesión?", False)
QUESTIONNAIRE = Questionnaire(SCALE, (LIKERT_USEFUL, LIKERT_TRUST, OPEN_CHANGE))


def answer_of(answers, question_id):
    return next(answer for answer in answers if answer.id == question_id)


def test_a_scale_needs_at_least_two_labels():
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(("Sí",), (LIKERT_USEFUL,))


def test_scale_labels_cannot_be_empty():
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(("Sí", "  "), (LIKERT_USEFUL,))


def test_a_questionnaire_needs_a_question():
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(SCALE, ())


def test_question_ids_cannot_repeat():
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(SCALE, (LIKERT_USEFUL, LIKERT_USEFUL))


@pytest.mark.parametrize(
    "question",
    [SurveyQuestion(" ", LIKERT, "t", True), SurveyQuestion("x", LIKERT, " ", True)],
)
def test_question_id_and_text_cannot_be_empty(question):
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(SCALE, (question,))


def test_likert_questions_are_always_required():
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(SCALE, (SurveyQuestion("x", LIKERT, "t", False),))


def test_answers_keep_the_questionnaire_order_and_text():
    answers = QUESTIONNAIRE.answers({"change": "Más contexto", "trust": 5, "useful": 4})

    assert answers == (
        Answer("useful", LIKERT, "El agente me fue útil", 4),
        Answer("trust", LIKERT, "Confío en el trabajo del agente", 5),
        Answer("change", OPEN, "¿Qué cambiarías de la sesión?", "Más contexto"),
    )


@pytest.mark.parametrize("point", [0, 6, 3.0, "3", True, None])
def test_a_likert_answer_is_a_whole_number_on_the_scale(point):
    with pytest.raises(InvalidSurveyAnswer):
        QUESTIONNAIRE.answers({"useful": point, "trust": 3})


@pytest.mark.parametrize("point", [1, 5])
def test_the_ends_of_the_scale_are_accepted(point):
    assert answer_of(QUESTIONNAIRE.answers({"useful": point, "trust": 3}), "useful").answer == point


def test_the_scale_length_sets_the_highest_point():
    seven = Questionnaire(tuple(f"Punto {number}" for number in range(1, 8)), (LIKERT_USEFUL,))

    assert seven.answers({"useful": 7})[0].answer == 7
    with pytest.raises(InvalidSurveyAnswer):
        seven.answers({"useful": 8})


def test_a_missing_likert_answer_is_rejected():
    with pytest.raises(InvalidSurveyAnswer, match="trust"):
        QUESTIONNAIRE.answers({"useful": 4})


def test_an_unknown_question_is_rejected():
    with pytest.raises(InvalidSurveyAnswer, match="extra"):
        QUESTIONNAIRE.answers({"useful": 4, "trust": 5, "extra": 3})


@pytest.mark.parametrize("given", [{}, {"change": None}, {"change": ""}, {"change": "   "}])
def test_an_optional_open_question_can_be_left_blank(given):
    answers = QUESTIONNAIRE.answers({"useful": 4, "trust": 5, **given})

    assert answer_of(answers, "change").answer is None


@pytest.mark.parametrize("given", [{}, {"change": None}, {"change": "  "}])
def test_a_required_open_question_needs_text(given):
    required = Questionnaire(SCALE, (SurveyQuestion("change", OPEN, "¿Qué cambiarías de la sesión?", True),))

    with pytest.raises(InvalidSurveyAnswer, match="change"):
        required.answers(given)


def test_an_open_answer_is_trimmed():
    answers = QUESTIONNAIRE.answers({"useful": 4, "trust": 5, "change": "  hola \n"})

    assert answer_of(answers, "change").answer == "hola"


def test_an_open_answer_has_at_most_2000_characters():
    longest = QUESTIONNAIRE.answers({"useful": 4, "trust": 5, "change": "x" * 2000})

    assert answer_of(longest, "change").answer == "x" * 2000
    with pytest.raises(InvalidSurveyAnswer, match="change"):
        QUESTIONNAIRE.answers({"useful": 4, "trust": 5, "change": "x" * 2001})


def test_an_open_answer_must_be_text():
    with pytest.raises(InvalidSurveyAnswer, match="change"):
        QUESTIONNAIRE.answers({"useful": 4, "trust": 5, "change": 5})
