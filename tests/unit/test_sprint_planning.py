from datetime import date

import pytest

from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.domain.development import Status
from agent_flow.domain.outcomes import COMPLETED, PLANNING_LIMIT_REACHED
from agent_flow.domain.planning import NotOwner, WrongStatus
from agent_flow.domain.sprint import EmptyBacklog, NoPlanning, PartlyPublished, PlanningInProgress
from agent_flow.infrastructure.sprint_repository.memory import MemorySprintRepository
from tests.fakes import FakePlanningWorkflow, FakeProductBacklog, FakeStoryTracker, finished, waiting

MACHINE = "this-machine"
TODAY = date(2026, 11, 24)


def item(key):
    return {"key": key, "summary": f"Story {key}", "description": "", "story_points": None}


def task(summary):
    return {"summary": summary, "description": "Do it.", "acceptance_criteria": ["It works."], "hours": 4}


BACKLOG = [item("SCRUM-1"), item("SCRUM-2")]
PLAN = {
    "goal": "Users can log in.",
    "stories": [
        {"key": "SCRUM-1", "story_points": 3, "tasks": [task("Form"), task("API")]},
        {"key": "SCRUM-2", "story_points": 2, "tasks": [task("Button")]},
    ],
}


def run_now(job):
    job()


def build(*results, backlog=BACKLOG, tracker=None, sprints=None, machine=MACHINE, run_in_background=run_now):
    workflow = FakePlanningWorkflow(results, plan=PLAN, records=[{"kind": "agent_proposal"}])
    tracker = tracker or FakeStoryTracker()
    sprints = sprints or MemorySprintRepository()
    service = SprintPlanning(
        sprints, FakeProductBacklog(backlog), tracker, workflow, machine, run_in_background, today=lambda: TODAY
    )
    return service, workflow, tracker


def test_start_runs_the_first_step_with_the_backlog_and_waits_for_the_answer():
    service, workflow, _ = build(waiting("Is the goal OK?"))

    planning = service.start(capacity=20, weeks=2)

    assert planning.sprint_number == 1
    assert workflow.calls == [("start", planning.id, ["SCRUM-1", "SCRUM-2"], 20)]
    current = service.current()
    assert current.status == Status.WAITING
    assert current.question == "Is the goal OK?"


def test_an_empty_backlog_starts_nothing():
    service, workflow, _ = build(backlog=[])

    with pytest.raises(EmptyBacklog):
        service.start(capacity=20, weeks=2)

    assert workflow.calls == []
    with pytest.raises(NoPlanning):
        service.current()


def test_only_one_open_planning_at_a_time():
    service, _, _ = build(waiting())
    service.start(capacity=20, weeks=2)

    with pytest.raises(PlanningInProgress):
        service.start(capacity=20, weeks=2)


def test_an_approved_plan_is_published_before_the_planning_finishes():
    service, _, tracker = build(waiting(), finished(COMPLETED, "The sprint plan was approved."))
    service.start(capacity=20, weeks=2)

    service.answer("yes")

    assert tracker.sprints == [("Sprint 1", "Users can log in.", TODAY, date(2026, 12, 8))]
    assert tracker.moved == [("sprint-1", ["SCRUM-1", "SCRUM-2"])]
    assert tracker.points == {"SCRUM-1": 3, "SCRUM-2": 2}
    assert tracker.tasks == [("SCRUM-1", "Form"), ("SCRUM-1", "API"), ("SCRUM-2", "Button")]
    sprint = service.current_sprint()
    assert sprint.tracker_id == "sprint-1"
    assert sprint.sprint_backlog == {"SCRUM-1": ["TASK-1", "TASK-2"], "SCRUM-2": ["TASK-3"]}
    planning = service.current()
    assert planning.is_completed()
    assert planning.summary == "The sprint plan was approved.\n\nPublished as sprint sprint-1 (stories: 2, tasks: 3)."


def test_a_failed_publication_stops_the_planning_and_retry_continues_without_duplicates():
    tracker = FakeStoryTracker(fail_at=("create_task", 2))
    service, _, _ = build(waiting(), finished(), finished(), tracker=tracker)
    service.start(capacity=20, weeks=2)

    service.answer("yes")

    assert service.current().status == Status.STOPPED
    assert service.current_sprint().sprint_backlog == {"SCRUM-1": ["TASK-1"]}

    service.retry()

    assert service.current().is_completed()
    assert len(tracker.sprints) == 1
    assert tracker.tasks == [("SCRUM-1", "Form"), ("SCRUM-1", "API"), ("SCRUM-2", "Button")]
    assert service.current_sprint().sprint_backlog == {"SCRUM-1": ["TASK-1", "TASK-2"], "SCRUM-2": ["TASK-3"]}


def test_a_partly_published_planning_cannot_be_abandoned_but_can_be_retried():
    tracker = FakeStoryTracker(fail_at=("create_task", 2))
    service, _, _ = build(waiting(), finished(), finished(), tracker=tracker)
    service.start(capacity=20, weeks=2)
    service.answer("yes")

    with pytest.raises(PartlyPublished):
        service.abandon()

    service.retry()

    assert service.current().is_completed()


def test_a_planning_that_reached_the_limit_publishes_nothing_and_allows_a_new_one():
    service, _, tracker = build(finished(PLANNING_LIMIT_REACHED, "Not approved."), waiting())
    first = service.start(capacity=20, weeks=2)

    assert service.current().outcome == PLANNING_LIMIT_REACHED
    assert tracker.sprints == []

    second = service.start(capacity=15, weeks=1)

    assert second.id != first.id
    assert second.sprint_number == 1


def test_after_a_completed_planning_the_next_one_is_for_the_next_sprint():
    service, _, _ = build(finished(), waiting())
    service.start(capacity=20, weeks=2)

    planning = service.start(capacity=20, weeks=2)

    assert planning.sprint_number == 2


def test_a_step_that_fails_stops_the_planning():
    service, _, _ = build(RuntimeError("the model is down"))

    service.start(capacity=20, weeks=2)

    assert service.current().status == Status.STOPPED


def test_records_are_only_shown_for_a_finished_planning():
    service, _, _ = build(waiting(), finished(PLANNING_LIMIT_REACHED, "Not approved."))
    service.start(capacity=20, weeks=2)

    with pytest.raises(WrongStatus):
        service.records()

    service.answer("no")

    assert service.records() == [{"kind": "agent_proposal"}]


def test_the_records_of_an_earlier_sprint_stay_available():
    service, _, _ = build(finished(), waiting())
    service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)

    assert service.finished_planning(1).sprint_number == 1
    assert service.records(1) == [{"kind": "agent_proposal"}]
    with pytest.raises(WrongStatus):
        service.records()


def test_the_records_skip_a_later_abandoned_planning_of_the_same_sprint():
    service, _, _ = build(finished(PLANNING_LIMIT_REACHED, "Not approved."), waiting())
    first = service.start(capacity=20, weeks=2)
    service.start(capacity=20, weeks=2)
    service.abandon()

    assert service.finished_planning().id == first.id


def test_an_unknown_sprint_has_no_records():
    service, _, _ = build(finished())
    service.start(capacity=20, weeks=2)

    with pytest.raises(NoPlanning, match="Sprint 7 has no planning"):
        service.records(7)


def test_only_the_machine_that_started_the_planning_can_answer():
    sprints = MemorySprintRepository()
    service, _, _ = build(waiting(), sprints=sprints)
    service.start(capacity=20, weeks=2)
    other, _, _ = build(sprints=sprints, machine="other-machine")

    with pytest.raises(NotOwner):
        other.answer("yes")


def test_abandon_closes_the_planning():
    service, _, _ = build(waiting(), waiting())
    service.start(capacity=20, weeks=2)

    planning = service.abandon()

    assert planning.status == Status.ABANDONED
    assert service.start(capacity=20, weeks=2).sprint_number == 1


def test_recover_stops_the_step_that_was_running():
    sprints = MemorySprintRepository()
    service, _, _ = build(sprints=sprints, run_in_background=lambda job: None)
    service.start(capacity=20, weeks=2)

    build(sprints=sprints)[0].recover()

    assert service.current().status == Status.STOPPED
