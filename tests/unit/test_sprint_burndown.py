from datetime import date, datetime

import pytest

from agent_flow.application.ports import PublishedSprint
from agent_flow.application.use_cases.sprint_burndown import SprintBurndown
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.sprint import NoPlanning, NotPlanned, NotPublished, Sprint
from agent_flow.domain.task import Task
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository
from tests.fakes import FakeDevelopmentWorkflow, FakePlanningWorkflow

MACHINE = "this-machine"
START, END, TODAY = date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 4)
SPRINT_BACKLOG = {"SCRUM-1": ["TASK-1", "TASK-2"], "SCRUM-2": ["TASK-3"]}
PUBLISHED = PublishedSprint("42", SPRINT_BACKLOG, START, END)


def tasks_proposal(story, hours):
    drafts = [{"summary": "A task", "description": "", "acceptance_criteria": ["Works"], "hours": value} for value in hours]
    return {"kind": "agent_proposal", "at": "2026-12-02T10:00:00+00:00", "agent": "developer", "step": "tasks",
            "round": 1, "story": story, "proposal": {"tasks": drafts}, "problems": []}


def review(stage, at="2026-12-02T10:05:00+00:00"):
    return {"kind": "human_review", "at": at, "stage": stage, "approved": True, "feedback": ""}


PLANNING_RECORDS = [
    tasks_proposal("SCRUM-1", [4, 5]),
    review("tasks"),
    tasks_proposal("SCRUM-2", [2.5]),
    review("tasks"),
    {"kind": "agent_proposal", "at": "2026-12-02T10:10:00+00:00", "agent": "developer", "step": "publish", "round": 1,
     "story": None, "proposal": {"sprint_id": "42", "stories": SPRINT_BACKLOG}, "problems": []},
]


def planned_sprint(number, sprint_backlog=SPRINT_BACKLOG):
    sprint = Sprint(number, "42", dict(sprint_backlog))
    sprint.start_planning(f"p{number}", MACHINE, capacity=20, weeks=1).finish(COMPLETED, "Published.")
    return sprint


def developed_task(key, development_id, completed=True):
    task = Task(key)
    development = task.start_development(development_id, MACHINE)
    if completed:
        development.finish(COMPLETED, "Committed.")
    else:
        development.stop()
        development.abandon(MACHINE)
    return task


def build(sprints, tasks=(), development_records=None, published=PUBLISHED):
    task_repository = MemoryTaskRepository()
    for task in tasks:
        task_repository.save(task)
    planning_workflow = FakePlanningWorkflow(published=published, records=PLANNING_RECORDS)
    development_workflow = FakeDevelopmentWorkflow(records_by_development=development_records or {})
    service = SprintBurndown(sprints, planning_workflow, task_repository, development_workflow, today=lambda: TODAY)
    return service, planning_workflow, development_workflow


def test_the_completed_developments_of_the_sprint_tasks_burn_their_hours():
    sprints = MemorySprintRepository()
    sprints.save(planned_sprint(1))
    tasks = [developed_task("TASK-1", "d1"), developed_task("TASK-2", "d2", completed=False)]
    service, planning_workflow, development_workflow = build(
        sprints, tasks, {"d1": [review("code", at=datetime(2026, 12, 3, 12).astimezone().isoformat())]}
    )

    metrics = service.metrics()

    assert (metrics.start, metrics.end, metrics.total_hours) == (START, END, 11.5)
    assert (metrics.tasks, metrics.completed_tasks, metrics.completion_rate) == (3, 1, 0.333)
    assert [day.remaining for day in metrics.burndown][:4] == [11.5, 7.5, 7.5, None]
    assert planning_workflow.calls == [("publication", "p1"), ("records", "p1")]
    assert development_workflow.calls == [("records", "d1")]


def test_the_burndown_of_an_earlier_sprint_while_the_next_one_is_being_planned():
    sprints = MemorySprintRepository()
    sprints.save(planned_sprint(1))
    next_sprint = Sprint(2)
    next_sprint.start_planning("p2", MACHINE, capacity=20, weeks=1)
    sprints.save(next_sprint)
    service, _, _ = build(sprints)

    assert service.metrics(1).tasks == 3
    with pytest.raises(NotPlanned):
        service.metrics()


def test_no_burndown_of_a_sprint_planned_before_the_publication_existed():
    sprints = MemorySprintRepository()
    sprint = Sprint(1)
    sprint.start_planning("p1", MACHINE, capacity=20, weeks=1).finish(COMPLETED, "Planned.")
    sprints.save(sprint)
    service, planning_workflow, _ = build(sprints)

    with pytest.raises(NotPublished):
        service.metrics(1)
    assert planning_workflow.calls == []


def test_no_burndown_of_a_sprint_published_to_the_mock_tracker_before_the_developer_published():
    sprints = MemorySprintRepository()
    sprints.save(planned_sprint(1))
    service, _, _ = build(sprints, published=None)

    with pytest.raises(NotPublished):
        service.metrics(1)


def test_no_burndown_without_the_sprint():
    service, _, _ = build(MemorySprintRepository())

    with pytest.raises(NoPlanning):
        service.metrics()
    with pytest.raises(NoPlanning):
        service.metrics(3)
