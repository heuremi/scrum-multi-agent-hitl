from datetime import datetime
from typing import Any

from pydantic import BaseModel

from agent_flow.domain.survey import Moment, Questionnaire, QuestionType, SurveyFlow, SurveyResponse


class SurveyQuestionResponse(BaseModel):
    id: str
    type: QuestionType
    text: str
    required: bool


class QuestionnaireResponse(BaseModel):
    """likert questions are answered with a point from 1 to the length of the scale; open ones with a text."""

    flow: SurveyFlow
    scale: list[str]
    questions: list[SurveyQuestionResponse]

    @classmethod
    def from_questionnaire(cls, flow: SurveyFlow, questionnaire: Questionnaire) -> "QuestionnaireResponse":
        return cls(
            flow=flow,
            scale=list(questionnaire.scale),
            questions=[
                SurveyQuestionResponse(id=q.id, type=q.type, text=q.text, required=q.required)
                for q in questionnaire.questions
            ],
        )


class AnswerSurveyRequest(BaseModel):
    """answers holds one value per question id; the questionnaire checks their types, so they are not converted here."""

    moment: Moment
    answers: dict[str, Any]


class SurveyAnswerResponse(BaseModel):
    id: str
    type: QuestionType
    text: str
    answer: int | str | None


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
                SurveyAnswerResponse(id=a.id, type=a.type, text=a.text, answer=a.answer) for a in response.answers
            ],
            scale=list(response.scale),
            at=response.at,
        )
