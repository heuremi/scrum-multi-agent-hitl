"""The survey a person answers about one session of a flow, with the questionnaire of that flow."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

MAX_OPEN_ANSWER = 2000  # characters of an open answer, without the spaces around it


class SurveyFlow(StrEnum):
    DEVELOPMENT = "development"
    SPRINT_PLANNING = "sprint_planning"
    USER_STORIES = "user_stories"


class Moment(StrEnum):
    """When the survey is asked about a session."""

    END = "end"


class QuestionType(StrEnum):
    LIKERT = "likert"  # a point of the questionnaire's scale
    OPEN = "open"  # a free text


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
class SurveyQuestion:
    id: str
    type: QuestionType
    text: str
    required: bool


@dataclass(frozen=True)
class Answer:
    """A question as it was asked and its answer: a point, a text, or None for an optional question left blank."""

    id: str
    type: QuestionType
    text: str
    answer: int | str | None


@dataclass(frozen=True)
class Questionnaire:
    """The questions of a flow's survey; every likert question uses the one scale, from 1 to its length."""

    scale: tuple[str, ...]
    questions: tuple[SurveyQuestion, ...]

    def __post_init__(self):
        if len(self.scale) < 2 or any(not _is_text(label) for label in self.scale):
            raise InvalidQuestionnaire("The scale needs at least two labels, none of them empty")
        if not self.questions:
            raise InvalidQuestionnaire("The questionnaire needs at least one question")
        ids = [question.id for question in self.questions]
        for question in self.questions:
            if not _is_text(question.id) or not _is_text(question.text):
                raise InvalidQuestionnaire("Every question needs an id and a text")
            if ids.count(question.id) > 1:
                raise InvalidQuestionnaire(f"The question id {question.id} is repeated")
            if question.type == QuestionType.LIKERT and not question.required:
                raise InvalidQuestionnaire(f"The likert question {question.id} must be required")

    def answers(self, given: Mapping[str, object]) -> tuple[Answer, ...]:
        """The answers in the questionnaire's order; raise InvalidSurveyAnswer if they do not fit it."""
        ids = {question.id for question in self.questions}
        unknown = [question_id for question_id in given if question_id not in ids]
        if unknown:
            raise InvalidSurveyAnswer("Unknown questions: " + ", ".join(unknown))
        return tuple(
            Answer(question.id, question.type, question.text, self._answer(question, given.get(question.id)))
            for question in self.questions
        )

    def _answer(self, question: SurveyQuestion, value: object) -> int | str | None:
        if question.type == QuestionType.LIKERT:
            return self._point(question, value)
        return _open_answer(question, value)

    def _point(self, question: SurveyQuestion, value: object) -> int:
        if value is None:
            raise InvalidSurveyAnswer(f"Missing answer to {question.id}")
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= len(self.scale):
            raise InvalidSurveyAnswer(
                f"The answer to {question.id} must be a whole number from 1 to {len(self.scale)}, not {value!r}"
            )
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


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())
