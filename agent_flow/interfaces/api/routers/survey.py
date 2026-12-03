from fastapi import APIRouter

from agent_flow.domain.survey import SurveyFlow
from agent_flow.interfaces.api.dependencies import SurveysDep
from agent_flow.interfaces.api.schemas.survey import AnsweredSurveyResponse, AnswerSurveyRequest, QuestionnaireResponse

router = APIRouter(prefix="/survey", tags=["survey"])


@router.get("/{flow}", response_model=QuestionnaireResponse)
def questionnaire(flow: SurveyFlow, service: SurveysDep):
    """The questionnaire asked after the sessions of the flow."""
    return QuestionnaireResponse.from_questionnaire(flow, service.questionnaire(flow))


@router.get("/{flow}/sessions/{session_id}", response_model=list[AnsweredSurveyResponse])
def responses(flow: SurveyFlow, session_id: str, service: SurveysDep):
    """The responses a session already has: a development, a sprint planning or a story run, by its id."""
    return [AnsweredSurveyResponse.from_response(response) for response in service.responses(flow, session_id)]


@router.post("/{flow}/sessions/{session_id}", status_code=201, response_model=AnsweredSurveyResponse)
def answer(flow: SurveyFlow, session_id: str, body: AnswerSurveyRequest, service: SurveysDep):
    """Save the response of a session at a moment; each session answers once per moment."""
    return AnsweredSurveyResponse.from_response(service.answer(flow, session_id, body.moment, body.answers))
