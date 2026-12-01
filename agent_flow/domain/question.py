"""The questions an agent asks the human while it works, and the human's answers.

Each question offers a few options. The human chooses one (or several, if the question
allows it), writes another answer, or says they do not know. An agent asks at most
MAX_QUESTIONS_PER_CALL questions at once, each with MIN_OPTIONS to MAX_OPTIONS options
(or none) and a header of at most MAX_HEADER characters.
"""

from typing import TypedDict

MAX_QUESTIONS_PER_CALL = 4
MIN_OPTIONS = 2
MAX_OPTIONS = 4
MAX_HEADER = 12


class Option(TypedDict):
    label: str
    description: str


class Question(TypedDict):
    """header is a short tag for the question, for example "Users"."""

    header: str
    question: str
    options: list[Option]
    multi_select: bool


class Answer(TypedDict):
    """selected holds the labels of the chosen options, other the answer the human wrote, and unknown that they do not know."""

    selected: list[str]
    other: str
    unknown: bool


Reply = str | list[Answer]
"""A text for a question asked as text, or one answer per question, in order."""

UNKNOWN = "No sé"


class AskedQuestion(TypedDict):
    """A question the agent asked and the human's answer as text (never its options).

    unknown is True when the human answered "No sé"; at is when the human answered.
    """

    question: str
    answer: str
    unknown: bool
    at: str


class InvalidReply(Exception):
    """The reply does not fit what was asked."""


def check_reply(questions: list[Question], reply: Reply) -> None:
    """Raise InvalidReply unless the reply is a text when nothing was asked with options, or one fitting answer per question."""
    if not questions:
        if not isinstance(reply, str):
            raise InvalidReply("This question is answered with a text")
        return
    if isinstance(reply, str) or len(reply) != len(questions):
        raise InvalidReply(f"Send one answer per question ({len(questions)}), in order")
    for question, answer in zip(questions, reply):
        problem = answer_problem(question, answer)
        if problem is not None:
            raise InvalidReply(f"{question['header']}: {problem}")


def answer_problem(question: Question, answer: Answer) -> str | None:
    """What is wrong with the answer to the question, or None if it fits."""
    selected, other = answer["selected"], answer["other"].strip()
    if answer["unknown"]:
        return "say you do not know without choosing or writing an answer" if selected or other else None
    if not selected and not other:
        return "choose an option, write another answer or say you do not know"
    labels = {option["label"] for option in question["options"]}
    if any(label not in labels for label in selected):
        return "choose only among its options"
    if not question["multi_select"] and len(selected) + bool(other) > 1:
        return "choose one option or write another answer, not both"
    return None


def answered(questions: list[Question], answers: list[Answer], at: str) -> list[AskedQuestion]:
    return [
        {"question": question["question"], "answer": answer_text(answer), "unknown": answer["unknown"], "at": at}
        for question, answer in zip(questions, answers)
    ]


def answer_text(answer: Answer) -> str:
    """The chosen labels and the written answer, or UNKNOWN when the human does not know."""
    if answer["unknown"]:
        return UNKNOWN
    other = answer["other"].strip()
    return ", ".join([*answer["selected"], *([other] if other else [])])


def format_asked(asked: list[AskedQuestion]) -> str:
    return "\n\n".join(f"Q: {item['question']}\nA: {item['answer']}" for item in asked)
