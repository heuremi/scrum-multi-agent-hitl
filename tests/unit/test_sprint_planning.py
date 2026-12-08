from datetime import date

import pytest

from agent_flow.application.ports import PublishedSprint
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.domain.backlog import Backlog, NoKickoff
from agent_flow.domain.development import Status
from agent_flow.domain.outcomes import COMPLETED, PLANNING_LIMIT_REACHED
from agent_flow.domain.planning import NotOwner, WrongStatus
from agent_flow.domain.question import InvalidReply
from agent_flow.domain.sprint import EmptyBacklog, NoPlanning, PlanningInProgress, SprintNotFinished
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun
from agent_flow.domain.task import Task
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from tests.fakes import FakePlanningWorkflow, FakeProductBacklog, backlogs_after_kickoff, done_tasks, finished, waiting

MACHINE = "this-machine"
TODAY = date(2026, 11, 24)
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = "The Developer needs your answers to estimate the candidate stories."


def item(key):
    return {"key": key, "summary": f"Story {key}", "description": "", "story_points": None}


BACKLOG = [item("SCRUM-1"), item("SCRUM-2")]
PUBLISHED = PublishedSprint(
    "42", {"SCRUM-1": ["SCRUM-10", "SCRUM-11"], "SCRUM-2": ["SCRUM-12"]}, TODAY, date(2026, 12, 8)
)
PUBLISHED_TASKS = ("SCRUM-10", "SCRUM-11", "SCRUM-12")


def run_now(job):
    job()


def build(
    *results,
    backlog=BACKLOG,
    sprints=None,
    machine=MACHINE,
    run_in_background=run_now,
    published=PUBLISHED,
    backlogs=None,
    tasks=None,
):
    workflow = FakePlanningWorkflow(results, published=published, records=[{"kind": "agent_proposal"}])
    sprints = sprints or MemorySprintRepository()
    backlogs = backlogs or backlogs_after_kickoff()
    tasks = tasks or MemoryTaskRepository()
    service = SprintPlanning(
        sprints, tasks, FakeProductBacklog(backlog), backlogs, workflow, machine, run_in_background, today=lambda: TODAY
    )
    return service, workflow


def test_start_runs_the_first_step_with_the_backlog_and_waits_for_the_answer():
    service, workflow = build(waiting("Is the goal OK?"))

    planning = service.start(capacity=20, weeks=2)

    assert planning.sprint_number == 1
    assert workflow.calls == [("start", planning.id, ["SCRUM-1", "SCRUM-2"], 20, "Sprint 1", TODAY, date(2026, 12, 8))]
    current = service.current()
    assert current.status == Status.WAITING
    assert current.question == "Is the goal OK?"


def test_the_planning_gets_the_product_goal_of_the_backlog():
    service, workflow = build(waiting(), backlogs=backlogs_after_kickoff("Teachers book rooms on their own."))

    service.start(capacity=20, weeks=2)

    assert workflow.product_goal == "Teachers book rooms on their own."


def abandoned_kickoff():
    backlogs = MemoryBacklogRepository()
    run = StoryRun("r1", "b1", Flow.GENERATE, MACHINE, status=RunStatus.ABANDONED)
    backlogs.save(Backlog("b1", "Write the stories", "Context", runs=[run]))
    return backlogs


@pytest.mark.parametrize("backlogs", [MemoryBacklogRepository, abandoned_kickoff])
def test_without_the_kickoff_the_planning_does_not_start(backlogs):
    sprints = MemorySprintRepository()
    service, workflow = build(waiting(), sprints=sprints, backlogs=backlogs())

    with pytest.raises(NoKickoff):
        service.start(capacity=20, weeks=2)

    assert workflow.calls == []
    assert sprints.current() is None


def test_an_empty_backlog_starts_nothing():
    service, workflow = build(backlog=[])

    with pytest.raises(EmptyBacklog):
        service.start(capacity=20, weeks=2)

    assert workflow.calls == []
    with pytest.raises(NoPlanning):
        service.current()


def test_only_one_open_planning_at_a_time():
    service, _ = build(waiting())
    service.start(capacity=20, weeks=2)

    with pytest.raises(PlanningInProgress):
        service.start(capacity=20, weeks=2)


def test_a_completed_planning_keeps_what_the_developer_published():
    service, workflow = build(waiting(), finished(COMPLETED, "Published as sprint 42."))
    service.start(capacity=20, weeks=2)

    service.answer("yes")

    sprint = service.current_sprint()
    assert sprint.tracker_id == "42"
    assert sprint.sprint_backlog == {"SCRUM-1": ["SCRUM-10", "SCRUM-11"], "SCRUM-2": ["SCRUM-12"]}
    planning = service.current()
    assert planning.is_completed()
    assert planning.summary == "Published as sprint 42."
    assert workflow.calls[-1] == ("publication", planning.id)


def test_a_planning_whose_publication_cannot_be_read_stops():
    service, workflow = build(waiting(), finished(COMPLETED), published=RuntimeError("no publication"))
    service.start(capacity=20, weeks=2)

    service.answer("yes")

    assert service.current().status == Status.STOPPED
    assert service.current_sprint().tracker_id is None


def test_a_planning_that_reached_the_limit_publishes_nothing_and_allows_a_new_one():
    service, workflow = build(finished(PLANNING_LIMIT_REACHED, "Not approved."), waiting())
    first = service.start(capacity=20, weeks=2)

    assert service.current().outcome == PLANNING_LIMIT_REACHED
    assert service.current_sprint().tracker_id is None
    assert ("publication", first.id) not in workflow.calls

    second = service.start(capacity=15, weeks=1)

    assert second.id != first.id
    assert second.sprint_number == 1


def test_after_a_completed_planning_the_next_one_is_for_the_next_sprint():
    service, _ = build(finished(), waiting(), tasks=done_tasks(*PUBLISHED_TASKS))
    service.start(capacity=20, weeks=2)

    planning = service.start(capacity=20, weeks=2)

    assert planning.sprint_number == 2


def test_the_next_sprint_waits_until_every_task_of_the_sprint_is_completed():
    service, workflow = build(finished(), waiting(), tasks=done_tasks("SCRUM-10"))
    service.start(capacity=20, weeks=2)

    with pytest.raises(SprintNotFinished) as error:
        service.start(capacity=20, weeks=2)

    assert str(error.value) == "Sprint 1 still has tasks to complete: SCRUM-11, SCRUM-12"
    assert service.current_sprint().number == 1
    assert service.pending_tasks(service.current_sprint()) == ["SCRUM-11", "SCRUM-12"]
    assert [call[0] for call in workflow.calls] == ["start", "publication"]


def test_a_task_whose_development_did_not_complete_is_pending():
    tasks = done_tasks("SCRUM-10", "SCRUM-11")
    task = Task("SCRUM-12")
    development = task.start_development("d-12", MACHINE)
    development.stop()
    development.abandon(MACHINE)
    tasks.save(task)
    service, _ = build(finished(), tasks=tasks)
    service.start(capacity=20, weeks=2)

    assert service.pending_tasks(service.current_sprint()) == ["SCRUM-12"]
    with pytest.raises(SprintNotFinished):
        service.start(capacity=20, weeks=2)


def test_the_next_sprint_can_be_planned_again_after_its_planning_was_abandoned():
    service, _ = build(finished(), waiting(), waiting(), tasks=done_tasks(*PUBLISHED_TASKS))
    service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)
    service.abandon()

    planning = service.start(capacity=20, weeks=2)

    assert planning.sprint_number == 2


def test_an_open_planning_of_the_next_sprint_still_answers_planning_in_progress():
    service, _ = build(finished(), waiting(), tasks=done_tasks(*PUBLISHED_TASKS))
    service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)

    with pytest.raises(PlanningInProgress):
        service.start(capacity=20, weeks=2)


def test_without_a_planned_sprint_nothing_is_pending():
    service, _ = build(waiting())

    assert service.pending_tasks(None) == []
    service.start(capacity=20, weeks=2)
    assert service.pending_tasks(service.current_sprint()) == []


def test_a_step_that_fails_stops_the_planning():
    service, _ = build(RuntimeError("the model is down"))

    service.start(capacity=20, weeks=2)

    assert service.current().status == Status.STOPPED


def test_records_are_only_shown_for_a_finished_planning():
    service, _ = build(waiting(), finished(PLANNING_LIMIT_REACHED, "Not approved."))
    service.start(capacity=20, weeks=2)

    with pytest.raises(WrongStatus):
        service.records()

    service.answer("no")

    assert service.records() == [{"kind": "agent_proposal"}]


def test_the_records_of_an_earlier_sprint_stay_available():
    service, _ = build(finished(), waiting(), tasks=done_tasks(*PUBLISHED_TASKS))
    service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)

    assert service.finished_planning(1).sprint_number == 1
    assert service.records(1) == [{"kind": "agent_proposal"}]
    with pytest.raises(WrongStatus):
        service.records()


def test_the_metrics_come_from_the_records_of_the_last_finished_planning():
    service, workflow = build(finished())
    service.start(capacity=20, weeks=2)
    workflow.recorded = [
        {"kind": "agent_proposal", "at": "2026-12-02T10:00:00+00:00", "agent": "product_owner", "step": "goal", "round": 1,
         "story": None, "proposal": {"goal": "Log in"}, "problems": []},
        {"kind": "human_review", "at": "2026-12-02T10:01:00+00:00", "stage": "goal", "approved": True, "feedback": ""},
    ]

    assert service.metrics(1).sprint_goal_approved is True


def test_the_records_skip_a_later_abandoned_planning_of_the_same_sprint():
    service, _ = build(finished(PLANNING_LIMIT_REACHED, "Not approved."), waiting())
    first = service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)
    service.abandon()

    assert service.finished_planning().id == first.id


def test_an_unknown_sprint_has_no_records():
    service, _ = build(finished())
    service.start(capacity=20, weeks=2)

    with pytest.raises(NoPlanning, match="Sprint 7 has no planning"):
        service.records(7)


def test_only_the_machine_that_started_the_planning_can_answer():
    sprints = MemorySprintRepository()
    service, _ = build(waiting(), sprints=sprints)
    service.start(capacity=20, weeks=2)
    other, _ = build(sprints=sprints, machine="other-machine")

    with pytest.raises(NotOwner):
        other.answer("yes")


def test_abandon_closes_the_planning():
    service, _ = build(waiting(), waiting())
    service.start(capacity=20, weeks=2)

    planning = service.abandon()

    assert planning.status == Status.ABANDONED
    assert service.start(capacity=20, weeks=2).sprint_number == 1


def test_recover_stops_the_step_that_was_running():
    sprints = MemorySprintRepository()
    service, _ = build(sprints=sprints, run_in_background=lambda job: None)
    service.start(capacity=20, weeks=2)

    build(sprints=sprints)[0].recover()

    assert service.current().status == Status.STOPPED


def test_questions_with_options_are_kept_and_answered_with_one_answer_each():
    service, workflow = build(waiting(ASKS, [LANGUAGE]), waiting("Are the tasks OK?"))
    planning = service.start(capacity=20, weeks=2)
    assert service.current().questions == [LANGUAGE]

    service.answer([PYTHON])

    assert workflow.calls[-1] == ("answer", planning.id, [PYTHON])
    assert service.current().questions == []


def test_a_text_reply_to_questions_with_options_is_rejected_and_nothing_runs():
    service, workflow = build(waiting(ASKS, [LANGUAGE]))
    service.start(capacity=20, weeks=2)
    with pytest.raises(InvalidReply):
        service.answer("Python")
    assert [call[0] for call in workflow.calls] == ["start"]
    assert service.current().status == Status.WAITING


def test_answers_with_options_to_a_review_are_rejected():
    service, workflow = build(waiting("Is the goal OK?"))
    service.start(capacity=20, weeks=2)
    with pytest.raises(InvalidReply):
        service.answer([PYTHON])
    assert [call[0] for call in workflow.calls] == ["start"]
