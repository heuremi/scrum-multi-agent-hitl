from collections.abc import Mapping
from datetime import UTC, datetime

from agent_flow.application.ports import (
    BacklogRepository,
    Questionnaires,
    SprintRepository,
    SurveyRepository,
    TaskRepository,
)
from agent_flow.domain.survey import Moment, NoSession, Questionnaire, SurveyFlow, SurveyResponse


class Surveys:
    """The survey about each session of a flow: a development, a sprint planning or a story run, by its id."""

    def __init__(
        self,
        questionnaires: Questionnaires,
        responses: SurveyRepository,
        tasks: TaskRepository,
        sprints: SprintRepository,
        backlogs: BacklogRepository,
        machine: str,
    ):
        self.questionnaires = questionnaires
        self.survey_responses = responses
        self.tasks = tasks
        self.sprints = sprints
        self.backlogs = backlogs
        self.machine = machine

    def questionnaire(self, flow: SurveyFlow) -> Questionnaire:
        return self.questionnaires.get(flow)

    def responses(self, flow: SurveyFlow, session_id: str) -> list[SurveyResponse]:
        self._key(flow, session_id)
        return self.survey_responses.of_session(session_id)

    def answer(self, flow: SurveyFlow, session_id: str, moment: Moment, given: Mapping[str, object]) -> SurveyResponse:
        """Any session that exists can answer, whatever its status."""
        key = self._key(flow, session_id)
        questionnaire = self.questionnaires.get(flow)
        response = SurveyResponse(
            flow=flow,
            session_id=session_id,
            key=key,
            moment=moment,
            answers=questionnaire.answers(given),
            scale=questionnaire.scale,
            machine=self.machine,
            at=datetime.now(UTC),
        )
        self.survey_responses.add(response)
        return response

    def _key(self, flow: SurveyFlow, session_id: str) -> str:
        """What the session worked on; raise NoSession if the flow has no session with that id."""
        if flow == SurveyFlow.DEVELOPMENT:
            development = self.tasks.development(session_id)
            if development:
                return development.task_key
        elif flow == SurveyFlow.SPRINT_PLANNING:
            planning = self.sprints.planning(session_id)
            if planning:
                return str(planning.sprint_number)
        else:
            backlog = self.backlogs.get()
            if backlog and any(run.id == session_id for run in backlog.runs):
                return session_id
        raise NoSession(flow, session_id)
