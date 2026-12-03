import pytest

from agent_flow.domain.survey import (
    NOT_APPLICABLE,
    Answer,
    InvalidQuestionnaire,
    InvalidSurveyAnswer,
    Option,
    Questionnaire,
    QuestionType,
    SurveyQuestion,
)

LIKERT = QuestionType.LIKERT
OPEN = QuestionType.OPEN
MULTIPLE = QuestionType.MULTIPLE
SCALE = ("Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo")
LIKERT_USEFUL = SurveyQuestion("useful", LIKERT, "El agente me fue útil", True)
LIKERT_TRUST = SurveyQuestion("trust", LIKERT, "Confío en el trabajo del agente", True)
OPEN_CHANGE = SurveyQuestion("change", OPEN, "¿Qué cambiarías de la sesión?", False)
QUESTIONNAIRE = Questionnaire(SCALE, (LIKERT_USEFUL, LIKERT_TRUST, OPEN_CHANGE))
USE_SCALE = ("No las usé", "Nada", "Poco", "Bastante", "Mucho")
USE = SurveyQuestion("use", LIKERT, "¿Cuánto usaste otras herramientas?", True, scale=USE_SCALE, scale_start=0)
ASKED = SurveyQuestion("asked", LIKERT, "Las preguntas eran claras.", True, not_applicable=True)
OPTIONS = (Option("knowledge", "Lo comparé"), Option("team", "Lo consulté"), Option("other", "Otro"))
HOW = SurveyQuestion("how", MULTIPLE, "¿Cómo lo verificaste?", True, options=OPTIONS)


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


def test_an_instruction_cannot_be_empty():
    with pytest.raises(InvalidQuestionnaire):
        Questionnaire(SCALE, (LIKERT_USEFUL,), instruction="  ")


def test_a_section_cannot_be_empty():
    with pytest.raises(InvalidQuestionnaire, match="useful"):
        Questionnaire(SCALE, (SurveyQuestion("useful", LIKERT, "t", True, section="  "),))


def test_the_questions_of_a_section_are_together():
    first = SurveyQuestion("a", LIKERT, "t", True, section="Historias")
    other = SurveyQuestion("b", LIKERT, "t", True, section="Criterios")
    back = SurveyQuestion("c", LIKERT, "t", True, section="Historias")

    Questionnaire(SCALE, (first, other, LIKERT_USEFUL))
    with pytest.raises(InvalidQuestionnaire, match="Historias"):
        Questionnaire(SCALE, (first, other, back))


def test_questions_without_a_section_cannot_be_split_by_one_either():
    titled = SurveyQuestion("a", LIKERT, "t", True, section="Historias")

    Questionnaire(SCALE, (LIKERT_USEFUL, titled, LIKERT_TRUST))


def test_only_likert_questions_can_be_not_applicable():
    with pytest.raises(InvalidQuestionnaire, match="change"):
        Questionnaire(SCALE, (SurveyQuestion("change", OPEN, "t", False, not_applicable=True),))


def test_only_likert_questions_have_their_own_scale():
    with pytest.raises(InvalidQuestionnaire, match="change"):
        Questionnaire(SCALE, (SurveyQuestion("change", OPEN, "t", False, scale=("a", "b")),))


@pytest.mark.parametrize("scale", [("a",), ("a", " ")])
def test_an_own_scale_needs_at_least_two_labels(scale):
    with pytest.raises(InvalidQuestionnaire, match="use"):
        Questionnaire(SCALE, (SurveyQuestion("use", LIKERT, "t", True, scale=scale),))


@pytest.mark.parametrize("start", [-1, True, 1.0])
def test_the_first_point_is_a_whole_number_from_zero(start):
    with pytest.raises(InvalidQuestionnaire, match="use"):
        Questionnaire(SCALE, (SurveyQuestion("use", LIKERT, "t", True, scale=USE_SCALE, scale_start=start),))


def test_the_first_point_needs_an_own_scale():
    with pytest.raises(InvalidQuestionnaire, match="use"):
        Questionnaire(SCALE, (SurveyQuestion("use", LIKERT, "t", True, scale_start=0),))


@pytest.mark.parametrize("options", [(), (Option("a", "A"),)])
def test_a_multiple_question_needs_at_least_two_options(options):
    with pytest.raises(InvalidQuestionnaire, match="how"):
        Questionnaire(SCALE, (SurveyQuestion("how", MULTIPLE, "t", True, options=options),))


def test_option_ids_cannot_repeat():
    with pytest.raises(InvalidQuestionnaire, match="how"):
        Questionnaire(SCALE, (SurveyQuestion("how", MULTIPLE, "t", True, options=(Option("a", "A"), Option("a", "B"))),))


@pytest.mark.parametrize("option", [Option(" ", "A"), Option("a", " ")])
def test_option_id_and_text_cannot_be_empty(option):
    with pytest.raises(InvalidQuestionnaire, match="how"):
        Questionnaire(SCALE, (SurveyQuestion("how", MULTIPLE, "t", True, options=(option, Option("b", "B"))),))


def test_only_multiple_questions_have_options():
    with pytest.raises(InvalidQuestionnaire, match="useful"):
        Questionnaire(SCALE, (SurveyQuestion("useful", LIKERT, "t", True, options=OPTIONS),))


def test_multiple_questions_are_always_required():
    with pytest.raises(InvalidQuestionnaire, match="how"):
        Questionnaire(SCALE, (SurveyQuestion("how", MULTIPLE, "t", False, options=OPTIONS),))


def test_a_questionnaire_keeps_its_instruction():
    assert Questionnaire(SCALE, (LIKERT_USEFUL,), instruction="Piensa en la propuesta").instruction == "Piensa en la propuesta"
    assert QUESTIONNAIRE.instruction is None


@pytest.mark.parametrize("point", [0, 4])
def test_a_question_with_its_own_scale_is_answered_on_it(point):
    assert Questionnaire(SCALE, (USE,)).answers({"use": point})[0].answer == point


@pytest.mark.parametrize("point", [5, -1, False, True])
def test_a_point_outside_the_own_scale_is_rejected(point):
    with pytest.raises(InvalidSurveyAnswer, match="use"):
        Questionnaire(SCALE, (USE,)).answers({"use": point})


def test_not_applicable_is_an_answer_where_the_question_allows_it():
    questionnaire = Questionnaire(SCALE, (ASKED,))

    assert questionnaire.answers({"asked": "not_applicable"})[0].answer == NOT_APPLICABLE
    assert questionnaire.answers({"asked": 2})[0].answer == 2


def test_not_applicable_is_rejected_where_the_question_does_not_allow_it():
    with pytest.raises(InvalidSurveyAnswer, match="useful"):
        QUESTIONNAIRE.answers({"useful": "not_applicable", "trust": 3})


def test_a_multiple_answer_keeps_the_marked_options_in_the_question_order():
    assert Questionnaire(SCALE, (HOW,)).answers({"how": ["team", "knowledge"]})[0].answer == ("knowledge", "team")


@pytest.mark.parametrize(
    "marked", [None, [], "knowledge", ["knowledge", "knowledge"], ["nope"], [1], {"knowledge": True}]
)
def test_a_multiple_answer_is_a_list_of_known_options_without_repeats(marked):
    with pytest.raises(InvalidSurveyAnswer, match="how"):
        Questionnaire(SCALE, (HOW,)).answers({"how": marked})


def test_answers_keep_what_each_question_was_asked_with():
    answers = Questionnaire(SCALE, (LIKERT_USEFUL, USE, HOW)).answers({"useful": 4, "use": 0, "how": ["other"]})

    assert answers == (
        Answer("useful", LIKERT, "El agente me fue útil", 4),
        Answer("use", LIKERT, "¿Cuánto usaste otras herramientas?", 0, scale=USE_SCALE, scale_start=0),
        Answer("how", MULTIPLE, "¿Cómo lo verificaste?", ("other",), options=OPTIONS),
    )
    assert (answers[0].scale, answers[0].scale_start, answers[0].options) == (None, 1, ())
