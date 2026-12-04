"""The survey a person answers about one session of a flow, with the questionnaire of that flow."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

MAX_OPEN_ANSWER = 2000  # characters of an open answer, without the spaces around it
NOT_APPLICABLE = "not_applicable"  # the answer to a likert question that does not apply


class SurveyFlow(StrEnum):
    DEVELOPMENT = "development"
    SPRINT_PLANNING = "sprint_planning"
    USER_STORIES = "user_stories"


class Moment(StrEnum):
    """When the survey is asked about a session."""

    END = "end"


class QuestionType(StrEnum):
    LIKERT = "likert"  # a point of the questionnaire's scale, or of the question's own
    OPEN = "open"  # a free text
    MULTIPLE = "multiple"  # one or more of the question's options


class InvalidQuestionnaire(ValueError):
    pass


class InvalidSurveyAnswer(ValueError):
    pass


class NoSession(Exception):
    def __init__(self, flow: SurveyFlow, session_id: str):
        super().__init__(f"There is no {flow} session {session_id}")


class SurveyAlreadyAnswered(Exception):
    def __init__(self, session_id: str, moment: Moment):
        super().__init__(f"The session {session_id} already answered the survey at {moment}")


@dataclass(frozen=True)
class Option:
    id: str
    text: str


@dataclass(frozen=True)
class SurveyQuestion:
    id: str
    type: QuestionType
    text: str
    required: bool
    not_applicable: bool = False  # likert: "does not apply" is an answer
    scale: tuple[str, ...] | None = None  # likert: its own scale, instead of the questionnaire's
    scale_start: int = 1  # the number of the first point of its own scale
    options: tuple[Option, ...] = ()  # multiple: what can be marked
    section: str | None = None  # the title the question is shown under, with the ones next to it


@dataclass(frozen=True)
class Answer:
    """A question as it was asked and its answer: a point, NOT_APPLICABLE, a text, the marked options, or None if blank."""

    id: str
    type: QuestionType
    text: str
    answer: int | str | tuple[str, ...] | None
    scale: tuple[str, ...] | None = None
    scale_start: int = 1
    options: tuple[Option, ...] = ()


@dataclass(frozen=True)
class Questionnaire:
    """The questions of a flow's survey; a likert question uses the one scale, from 1, unless it has its own."""

    scale: tuple[str, ...]
    questions: tuple[SurveyQuestion, ...]
    instruction: str | None = None  # what to keep in mind while answering

    def __post_init__(self):
        if not _is_scale(self.scale):
            raise InvalidQuestionnaire("The scale needs at least two labels, none of them empty")
        if self.instruction is not None and not _is_text(self.instruction):
            raise InvalidQuestionnaire("The instruction cannot be empty")
        if not self.questions:
            raise InvalidQuestionnaire("The questionnaire needs at least one question")
        ids = [question.id for question in self.questions]
        for question in self.questions:
            if not _is_text(question.id) or not _is_text(question.text):
                raise InvalidQuestionnaire("Every question needs an id and a text")
            if ids.count(question.id) > 1:
                raise InvalidQuestionnaire(f"The question id {question.id} is repeated")
            if question.type != QuestionType.OPEN and not question.required:
                raise InvalidQuestionnaire(f"The {question.type} question {question.id} must be required")
            _check_likert_fields(question)
            _check_options(question)
        _check_sections(self.questions)

    def answers(self, given: Mapping[str, object]) -> tuple[Answer, ...]:
        """The answers in the questionnaire's order; raise InvalidSurveyAnswer if they do not fit it."""
        ids = {question.id for question in self.questions}
        unknown = [question_id for question_id in given if question_id not in ids]
        if unknown:
            raise InvalidSurveyAnswer("Unknown questions: " + ", ".join(unknown))
        return tuple(
            Answer(
                question.id,
                question.type,
                question.text,
                self._answer(question, given.get(question.id)),
                scale=question.scale,
                scale_start=question.scale_start,
                options=question.options,
            )
            for question in self.questions
        )

    def _answer(self, question: SurveyQuestion, value: object) -> int | str | tuple[str, ...] | None:
        if question.type == QuestionType.LIKERT:
            return self._point(question, value)
        if question.type == QuestionType.MULTIPLE:
            return _marked_options(question, value)
        return _open_answer(question, value)

    def _point(self, question: SurveyQuestion, value: object) -> int | str:
        if value is None:
            raise InvalidSurveyAnswer(f"Missing answer to {question.id}")
        if question.not_applicable and value == NOT_APPLICABLE:
            return NOT_APPLICABLE
        first = question.scale_start
        last = first + len(question.scale or self.scale) - 1
        if isinstance(value, bool) or not isinstance(value, int) or not first <= value <= last:
            allowed = f"a whole number from {first} to {last}"
            if question.not_applicable:
                allowed += f" or {NOT_APPLICABLE!r}"
            raise InvalidSurveyAnswer(f"The answer to {question.id} must be {allowed}, not {value!r}")
        return value


@dataclass(frozen=True)
class SurveyResponse:
    """What a machine answered about one session at one moment, with the questions and the scale it saw."""

    flow: SurveyFlow
    session_id: str
    key: str  # what the session worked on: the task, the sprint number or the story run
    moment: Moment
    answers: tuple[Answer, ...]
    scale: tuple[str, ...]
    machine: str
    at: datetime


def _open_answer(question: SurveyQuestion, value: object) -> str | None:
    if value is not None and not isinstance(value, str):
        raise InvalidSurveyAnswer(f"The answer to {question.id} must be a text")
    text = (value or "").strip()
    if len(text) > MAX_OPEN_ANSWER:
        raise InvalidSurveyAnswer(f"The answer to {question.id} has more than {MAX_OPEN_ANSWER} characters")
    if text:
        return text
    if question.required:
        raise InvalidSurveyAnswer(f"Missing answer to {question.id}")
    return None


def _marked_options(question: SurveyQuestion, value: object) -> tuple[str, ...]:
    """The marked options, in the question's order."""
    if value is None or value == []:
        raise InvalidSurveyAnswer(f"Missing answer to {question.id}")
    ids = [option.id for option in question.options]
    if not isinstance(value, list) or any(not isinstance(marked, str) or marked not in ids for marked in value):
        raise InvalidSurveyAnswer(f"The answer to {question.id} must be a list of its options: " + ", ".join(ids))
    if len(set(value)) < len(value):
        raise InvalidSurveyAnswer(f"The answer to {question.id} repeats an option")
    return tuple(option for option in ids if option in value)


def _check_likert_fields(question: SurveyQuestion) -> None:
    """Only a likert question can be not applicable or have its own scale, which starts at a whole number from 0."""
    if question.type != QuestionType.LIKERT:
        if question.not_applicable or question.scale is not None or question.scale_start != 1:
            raise InvalidQuestionnaire(
                f"The {question.type} question {question.id} cannot be not applicable or have a scale"
            )
        return
    start = question.scale_start
    if question.scale is None:
        if start != 1 or isinstance(start, bool):
            raise InvalidQuestionnaire(f"The question {question.id} needs its own scale to say where it starts")
        return
    if not _is_scale(question.scale):
        raise InvalidQuestionnaire(f"The scale of {question.id} needs at least two labels, none of them empty")
    if isinstance(start, bool) or not isinstance(start, int) or start < 0:
        raise InvalidQuestionnaire(f"The scale of {question.id} must start at a whole number from 0, not {start!r}")


def _check_options(question: SurveyQuestion) -> None:
    """A multiple question needs two options or more, with different ids; the other questions have none."""
    if question.type != QuestionType.MULTIPLE:
        if question.options:
            raise InvalidQuestionnaire(f"The {question.type} question {question.id} cannot have options")
        return
    if len(question.options) < 2:
        raise InvalidQuestionnaire(f"The question {question.id} needs at least two options")
    ids = [option.id for option in question.options]
    for option in question.options:
        if not _is_text(option.id) or not _is_text(option.text):
            raise InvalidQuestionnaire(f"Every option of {question.id} needs an id and a text")
        if ids.count(option.id) > 1:
            raise InvalidQuestionnaire(f"The option {option.id} of {question.id} is repeated")


def _check_sections(questions: tuple[SurveyQuestion, ...]) -> None:
    """A section has a title and its questions are together."""
    closed: set[str] = set()
    current = None
    for question in questions:
        section = question.section
        if section is not None and not _is_text(section):
            raise InvalidQuestionnaire(f"The section of {question.id} cannot be empty")
        if section == current:
            continue
        if section in closed:
            raise InvalidQuestionnaire(f"The questions of the section {section!r} must be together")
        if current is not None:
            closed.add(current)
        current = section


def _is_scale(labels: object) -> bool:
    return isinstance(labels, tuple) and len(labels) >= 2 and all(_is_text(label) for label in labels)


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())
