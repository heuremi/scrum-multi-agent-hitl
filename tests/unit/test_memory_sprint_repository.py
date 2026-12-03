import pytest

from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.sprint import PlanningInProgress, Sprint, SprintAlreadyPlanned
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository


def sprint_with_planning(number=1, planning_id="p1", machine="m1"):
    sprint = Sprint(number)
    sprint.start_planning(planning_id, machine, capacity=20, weeks=2)
    return sprint


def test_there_is_no_current_sprint_before_the_first_planning():
    assert MemorySprintRepository().current() is None


def test_the_current_sprint_is_the_highest_number_with_its_plannings_and_tasks():
    sprints = MemorySprintRepository()
    first = sprint_with_planning(1, "p1")
    first.current_planning().finish(COMPLETED, "Published.")
    sprints.save(first)
    second = sprint_with_planning(2, "p2")
    second.tracker_id = "42"
    second.add_task("SCRUM-1", "SCRUM-10")
    sprints.save(second)

    current = sprints.current()

    assert current == second
    assert current is not second


def test_changes_are_kept_only_when_saved():
    sprints = MemorySprintRepository()
    sprints.save(sprint_with_planning())

    sprints.current().add_task("SCRUM-1", "SCRUM-10")

    assert sprints.current().sprint_backlog == {}


def test_a_second_open_planning_for_the_same_sprint_is_rejected():
    sprints = MemorySprintRepository()
    sprints.save(sprint_with_planning(planning_id="p1", machine="m1"))

    with pytest.raises(PlanningInProgress):
        sprints.save(sprint_with_planning(planning_id="p2", machine="m2"))


def test_a_new_planning_for_a_planned_sprint_is_rejected():
    sprints = MemorySprintRepository()
    planned = sprint_with_planning(planning_id="p1")
    planned.current_planning().finish(COMPLETED, "Published.")
    sprints.save(planned)

    with pytest.raises(SprintAlreadyPlanned):
        sprints.save(sprint_with_planning(planning_id="p2"))


def test_gets_a_sprint_by_its_number():
    sprints = MemorySprintRepository()
    sprints.save(sprint_with_planning(1))

    assert sprints.get(1).current_planning().id == "p1"
    assert sprints.get(2) is None


def test_finds_the_open_planning_of_a_machine():
    sprints = MemorySprintRepository()
    sprints.save(sprint_with_planning(machine="m1"))

    assert sprints.open_planning_on("m1").id == "p1"
    assert sprints.open_planning_on("m2") is None


def test_finds_a_planning_by_id():
    sprints = MemorySprintRepository()
    sprints.save(sprint_with_planning(2, "p1"))

    assert sprints.planning("p1").sprint_number == 2
    assert sprints.planning("nope") is None
