from datetime import datetime
from typing import Any

from pydantic import BaseModel

from agent_flow.domain.survey import Moment, Option, Questionnaire, QuestionType, SurveyFlow, SurveyResponse


class SurveyOptionResponse(BaseModel):
    id: str
    text: str


class SurveyQuestionResponse(BaseModel):
    """scale is the question's own scale, numbered from scale_start; null when it uses the questionnaire's, from 1."""

    id: str
    type: QuestionType
    text: str
    required: bool
    not_applicable: bool
    scale: list[str] | None
    scale_start: int
    options: list[SurveyOptionResponse]
    section: str | None  # the title it is shown under, with the questions next to it


class QuestionnaireResponse(BaseModel):
    """How to answer: likert, a point of its scale or "not_applicable" if allowed; open, a text; multiple, option ids."""

    flow: SurveyFlow
    instruction: str | None
    scale: list[str]
    questions: list[SurveyQuestionResponse]

    @classmethod
    def from_questionnaire(cls, flow: SurveyFlow, questionnaire: Questionnaire) -> "QuestionnaireResponse":
        return cls(
            flow=flow,
            instruction=questionnaire.instruction,
            scale=list(questionnaire.scale),
            questions=[
                SurveyQuestionResponse(
                    id=q.id,
                    type=q.type,
                    text=q.text,
                    required=q.required,
                    not_applicable=q.not_applicable,
                    scale=_labels(q.scale),
                    scale_start=q.scale_start,
                    options=_options(q.options),
                    section=q.section,
                )
                for q in questionnaire.questions
            ],
        )


class AnswerSurveyRequest(BaseModel):
    """answers holds one value per question id; the questionnaire checks their types, so they are not converted here."""

    moment: Moment
    answers: dict[str, Any]


class SurveyAnswerResponse(BaseModel):
    """An answer with the scale of its own or the options the question had when it was asked."""

    id: str
    type: QuestionType
    text: str
    answer: int | str | list[str] | None
    scale: list[str] | None
    scale_start: int
    options: list[SurveyOptionResponse]


class AnsweredSurveyResponse(BaseModel):
    """A response as it was given, with the questions and the scale it was given with."""

    moment: Moment
    answers: list[SurveyAnswerResponse]
    scale: list[str]
    at: datetime

    @classmethod
    def from_response(cls, response: SurveyResponse) -> "AnsweredSurveyResponse":
        return cls(
            moment=response.moment,
            answers=[
                SurveyAnswerResponse(
                    id=a.id,
                    type=a.type,
                    text=a.text,
                    answer=list(a.answer) if isinstance(a.answer, tuple) else a.answer,
                    scale=_labels(a.scale),
                    scale_start=a.scale_start,
                    options=_options(a.options),
                )
                for a in response.answers
            ],
            scale=list(response.scale),
            at=response.at,
        )


def _labels(scale: tuple[str, ...] | None) -> list[str] | None:
    return None if scale is None else list(scale)


def _options(options: tuple[Option, ...]) -> list[SurveyOptionResponse]:
    return [SurveyOptionResponse(id=option.id, text=option.text) for option in options]
