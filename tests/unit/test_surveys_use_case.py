import pytest

from agent_flow.application.use_cases.survey import Surveys
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.sprint import Sprint
from agent_flow.domain.story_run import Flow
from agent_flow.domain.survey import InvalidSurveyAnswer, Moment, NoSession, SurveyAlreadyAnswered, SurveyFlow
from agent_flow.domain.task import Task
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.survey import MemorySurveyRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from tests.fakes import QUESTIONNAIRE, SURVEY_SCALE, FakeQuestionnaires

MACHINE = "this-machine"
GIVEN = {"useful": 4, "trust": 5}
DEVELOPMENT = SurveyFlow.DEVELOPMENT
SPRINT_PLANNING = SurveyFlow.SPRINT_PLANNING
USER_STORIES = SurveyFlow.USER_STORIES
END = Moment.END


def build(backlogs=None, finished_development=False):
    """Surveys over a task SCRUM-1 with development d1, sprint 2 with planning p1 and a backlog with run r1."""
    tasks = MemoryTaskRepository()
    task = Task("SCRUM-1")
    development = task.start_development("d1", "m1")
    if finished_development:
        development.finish(COMPLETED, "Done.")
    tasks.save(task)
    sprints = MemorySprintRepository()
    sprint = Sprint(2)
    sprint.start_planning("p1", "m1", capacity=20, weeks=2)
    sprints.save(sprint)
    if backlogs is None:
        backlogs = MemoryBacklogRepository()
        backlog = Backlog("b1", "Build a shop.", "")
        backlog.start_run("r1", Flow.GENERATE, "m1")
        backlogs.save(backlog)
    return Surveys(FakeQuestionnaires(), MemorySurveyRepository(), tasks, sprints, backlogs, MACHINE)


def test_answering_a_development_keeps_the_task_as_key():
    surveys = build()

    response = surveys.answer(DEVELOPMENT, "d1", END, GIVEN)

    assert response.key == "SCRUM-1"
    assert response.flow == DEVELOPMENT
    assert response.session_id == "d1"
    assert response.moment == END
    assert response.machine == MACHINE
    assert response.scale == SURVEY_SCALE
    assert response.at.tzinfo is not None
    assert [answer.answer for answer in response.answers] == [4, 5, None]
    assert surveys.responses(DEVELOPMENT, "d1") == [response]


def test_answering_a_planning_keeps_the_sprint_number_as_key():
    assert build().answer(SPRINT_PLANNING, "p1", END, GIVEN).key == "2"


def test_answering_a_story_run_keeps_the_run_as_key():
    assert build().answer(USER_STORIES, "r1", END, GIVEN).key == "r1"


@pytest.mark.parametrize(
    "flow, session_id",
    [(DEVELOPMENT, "nope"), (SPRINT_PLANNING, "d1"), (USER_STORIES, "nope")],
)
def test_an_unknown_session_raises_no_session(flow, session_id):
    surveys = build()

    with pytest.raises(NoSession):
        surveys.answer(flow, session_id, END, GIVEN)
    with pytest.raises(NoSession):
        surveys.responses(flow, session_id)


def test_story_runs_without_a_backlog_raise_no_session():
    surveys = build(backlogs=MemoryBacklogRepository())

    with pytest.raises(NoSession):
        surveys.answer(USER_STORIES, "r1", END, GIVEN)


def test_a_second_answer_at_the_same_moment_is_rejected():
    surveys = build()
    surveys.answer(DEVELOPMENT, "d1", END, GIVEN)

    with pytest.raises(SurveyAlreadyAnswered):
        surveys.answer(DEVELOPMENT, "d1", END, GIVEN)


def test_invalid_answers_are_not_saved():
    surveys = build()

    with pytest.raises(InvalidSurveyAnswer):
        surveys.answer(DEVELOPMENT, "d1", END, {"useful": 9, "trust": 5})

    assert surveys.responses(DEVELOPMENT, "d1") == []


def test_a_finished_session_can_also_answer():
    surveys = build(finished_development=True)

    assert surveys.answer(DEVELOPMENT, "d1", END, GIVEN).key == "SCRUM-1"


def test_a_session_without_answers_has_no_responses():
    assert build().responses(DEVELOPMENT, "d1") == []


def test_the_questionnaire_comes_from_the_questionnaires():
    assert build().questionnaire(USER_STORIES) == QUESTIONNAIRE
