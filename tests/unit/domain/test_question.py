import pytest

from agent_flow.domain.question import InvalidReply, answer_problem, answer_text, answered, check_reply
from tests.fakes import QUESTION

SEVERAL = {**QUESTION, "multi_select": True}


def answer(selected=(), other="", unknown=False):
    return {"selected": list(selected), "other": other, "unknown": unknown}


def test_a_question_asked_as_text_takes_a_text():
    check_reply([], "Students")
    with pytest.raises(InvalidReply):
        check_reply([], [answer(["Teachers"])])


@pytest.mark.parametrize("reply", ["Teachers", [], [answer(["Teachers"]), answer(["Teachers"])]])
def test_questions_with_options_take_one_answer_each(reply):
    with pytest.raises(InvalidReply, match="one answer per question"):
        check_reply([QUESTION], reply)


def test_the_error_names_the_question_that_was_answered_wrong():
    with pytest.raises(InvalidReply, match="Users: choose only among its options"):
        check_reply([QUESTION], [answer(["Students"])])


@pytest.mark.parametrize(
    "question, given",
    [
        (QUESTION, answer(["Teachers"])),
        (QUESTION, answer(other="Only the staff")),
        (QUESTION, answer(unknown=True)),
        (SEVERAL, answer(["Teachers", "Everyone"], other="And the staff")),
    ],
)
def test_answers_that_fit(question, given):
    assert answer_problem(question, given) is None


@pytest.mark.parametrize(
    "question, given",
    [
        (QUESTION, answer()),
        (QUESTION, answer(other="   ")),
        (QUESTION, answer(["Teachers", "Everyone"])),
        (QUESTION, answer(["Teachers"], other="Only the staff")),
        (QUESTION, answer(["Teachers"], unknown=True)),
        (SEVERAL, answer(["Students"])),
    ],
)
def test_answers_that_do_not_fit(question, given):
    assert answer_problem(question, given) is not None


@pytest.mark.parametrize(
    "given, text",
    [
        (answer(["Teachers"]), "Teachers"),
        (answer(["Teachers", "Everyone"], other=" And the staff "), "Teachers, Everyone, And the staff"),
        (answer(unknown=True), "No sé"),
    ],
)
def test_only_the_answer_is_kept_as_text(given, text):
    assert answer_text(given) == text


def test_only_the_no_se_choice_marks_an_answer_as_unknown():
    pairs = answered([QUESTION, QUESTION], [answer(other="no se"), answer(unknown=True)], "2026-11-30T12:00:00+00:00")

    assert [(pair["answer"], pair["unknown"]) for pair in pairs] == [("no se", False), ("No sé", True)]
