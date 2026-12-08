from datetime import date

import pytest

from agent_flow.domain.development import Status
from agent_flow.domain.outcomes import COMPLETED, PLANNING_LIMIT_REACHED
from agent_flow.domain.planning import NotOwner, WrongStatus
from agent_flow.domain.question import InvalidReply
from agent_flow.domain.sprint import (
    NoPlanning,
    NoSprintPlanned,
    NotInSprint,
    NotPlanned,
    NotPositive,
    NotPublished,
    PartlyPublished,
    PlanningInProgress,
    Sprint,
    SprintAlreadyPlanned,
    SprintNotFinished,
    last_planned_number,
    sprint_dates,
    sprint_to_plan,
)

MACHINE = "this-machine"
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = "The Developer needs your answers to estimate the candidate stories."


def start(sprint, planning_id="p1"):
    return sprint.start_planning(planning_id, MACHINE, capacity=20, weeks=2)


def planned_sprint(number=1):
    sprint = Sprint(number)
    start(sprint).finish(COMPLETED, "Published.")
    return sprint


def test_the_published_planning_is_the_completed_one_once_the_sprint_is_in_the_tracker():
    sprint = Sprint(1)
    start(sprint).finish(PLANNING_LIMIT_REACHED, "Limit reached.")
    with pytest.raises(NotPlanned):
        sprint.published_planning()

    completed = start(sprint, "p2")
    completed.finish(COMPLETED, "Planned before the publication existed.")
    with pytest.raises(NotPublished):
        sprint.published_planning()

    sprint.tracker_id = "42"
    assert sprint.published_planning() == completed


def test_starting_a_planning_adds_an_open_planning():
    sprint = Sprint(1)

    planning = start(sprint)

    assert sprint.current_planning() == planning
    assert planning.is_open()
    assert (planning.sprint_number, planning.capacity, planning.weeks) == (1, 20, 2)


def test_only_one_open_planning_per_sprint():
    sprint = Sprint(1)
    start(sprint)

    with pytest.raises(PlanningInProgress):
        start(sprint, "p2")


def test_a_completed_planning_closes_the_sprint():
    with pytest.raises(SprintAlreadyPlanned):
        start(planned_sprint(), "p2")


@pytest.mark.parametrize("status, outcome", [(Status.FINISHED, PLANNING_LIMIT_REACHED), (Status.ABANDONED, None)])
def test_a_planning_that_ended_badly_allows_a_new_one(status, outcome):
    sprint = Sprint(1)
    first = start(sprint)
    first.status, first.outcome = status, outcome

    second = start(sprint, "p2")

    assert sprint.current_planning() == second
    assert not sprint.is_planned()


@pytest.mark.parametrize("capacity, weeks", [(0, 2), (20, 0), (-5, 2), (20, 1.5)])
def test_capacity_and_weeks_must_be_positive_whole_numbers(capacity, weeks):
    with pytest.raises(NotPositive):
        Sprint(1).start_planning("p1", MACHINE, capacity, weeks)


def test_a_sprint_without_plannings_has_no_current_planning():
    with pytest.raises(NoPlanning, match="Sprint 1 has no planning"):
        Sprint(1).current_planning()


def test_a_planning_cannot_be_abandoned_once_publishing_started():
    sprint = Sprint(1)
    planning = start(sprint)
    planning.stop()
    sprint.tracker_id = "42"

    with pytest.raises(PartlyPublished):
        sprint.abandon_planning(MACHINE)

    assert planning.status == Status.STOPPED


def test_a_planning_that_published_nothing_can_be_abandoned():
    sprint = Sprint(1)
    start(sprint).stop()

    assert sprint.abandon_planning(MACHINE).status == Status.ABANDONED


def test_the_last_finished_planning_skips_later_ones_that_did_not_finish():
    sprint = Sprint(1)
    first = start(sprint)
    first.finish(PLANNING_LIMIT_REACHED, "Not approved.")
    start(sprint, "p2").status = Status.ABANDONED

    assert sprint.last_finished_planning() == first


def test_without_a_finished_planning_the_status_says_why():
    sprint = Sprint(2)
    start(sprint)

    with pytest.raises(WrongStatus, match="The planning of sprint 2 is running"):
        sprint.last_finished_planning()


def test_only_the_machine_that_started_the_planning_can_answer():
    planning = start(Sprint(3))
    planning.wait_for_answer("Is the goal OK?")

    with pytest.raises(NotOwner, match="The planning of sprint 3 runs on another machine"):
        planning.answer("other-machine", "yes")


def test_the_first_planning_is_for_sprint_1():
    assert sprint_to_plan(None) == Sprint(1)


def test_the_next_planning_stays_on_a_sprint_that_is_not_planned():
    sprint = Sprint(2)

    assert sprint_to_plan(sprint) is sprint


def test_the_next_planning_moves_to_the_next_sprint_once_planned():
    assert sprint_to_plan(planned_sprint(1)) == Sprint(2)


def test_tasks_are_added_per_story_in_order():
    sprint = Sprint(1)

    sprint.add_task("SCRUM-1", "SCRUM-10")
    sprint.add_task("SCRUM-1", "SCRUM-11")

    assert sprint.tasks_of("SCRUM-1") == ["SCRUM-10", "SCRUM-11"]
    assert sprint.tasks_of("SCRUM-2") == []


def test_the_tasks_of_a_sprint_are_listed_story_by_story():
    sprint = Sprint(1, "42", {"US-1": ["T-1", "T-2"], "US-2": ["T-3"]})

    assert sprint.task_keys() == ["T-1", "T-2", "T-3"]


def test_there_is_no_planned_sprint_before_the_first_planning():
    assert last_planned_number(None) is None


def test_the_first_sprint_being_planned_leaves_no_planned_sprint():
    sprint = Sprint(1)
    start(sprint)

    assert last_planned_number(sprint) is None


def test_a_planned_sprint_is_the_last_planned_one():
    assert last_planned_number(planned_sprint(1)) == 1


def test_while_the_next_sprint_is_planned_the_previous_one_is_the_last_planned():
    sprint = Sprint(2)
    start(sprint, "p2")

    assert last_planned_number(sprint) == 1


def test_an_abandoned_planning_of_the_next_sprint_keeps_the_previous_one():
    sprint = Sprint(2)
    planning = start(sprint, "p2")
    planning.stop()
    planning.abandon(MACHINE)

    assert last_planned_number(sprint) == 1


def test_a_first_sprint_partly_published_is_not_planned_yet():
    sprint = Sprint(1, "42", {"US-1": ["T-1"]})
    start(sprint)

    assert last_planned_number(sprint) is None


def test_the_messages_say_what_is_missing():
    assert str(NoSprintPlanned()) == "No sprint has been planned: plan a sprint before developing its tasks"
    assert str(NotInSprint("SCRUM-99", 1)) == "SCRUM-99 is not a task of sprint 1"


def test_pending_tasks_are_the_tasks_not_done_in_order():
    sprint = Sprint(1, "42", {"US-1": ["T-1", "T-2"], "US-2": ["T-3"]})

    assert sprint.pending_tasks({"T-2"}) == ["T-1", "T-3"]
    assert sprint.pending_tasks({"T-1", "T-2", "T-3"}) == []


def test_a_sprint_without_published_tasks_has_nothing_pending():
    assert Sprint(1).pending_tasks(set()) == []


def test_sprint_not_finished_names_the_pending_tasks():
    assert str(SprintNotFinished(1, ["SCRUM-12", "SCRUM-14"])) == "Sprint 1 still has tasks to complete: SCRUM-12, SCRUM-14"


def test_a_sprint_lasts_the_given_weeks():
    assert sprint_dates(date(2026, 11, 24), 2) == (date(2026, 11, 24), date(2026, 12, 8))


def test_planning_questions_with_options_wait_until_answered():
    planning = start(Sprint(4))
    planning.wait_for_answer(ASKS, [LANGUAGE])
    assert planning.questions == [LANGUAGE]
    planning.answer(MACHINE, [PYTHON])
    assert (planning.status, planning.question, planning.questions) == (Status.RUNNING, None, [])


def test_planning_questions_with_options_are_not_answered_with_a_text():
    planning = start(Sprint(4))
    planning.wait_for_answer(ASKS, [LANGUAGE])
    with pytest.raises(InvalidReply):
        planning.answer(MACHINE, "Python")
    assert planning.status == Status.WAITING and planning.questions == [LANGUAGE]


def test_abandoning_a_planning_clears_its_questions():
    planning = start(Sprint(4))
    planning.wait_for_answer(ASKS, [LANGUAGE])
    planning.abandon(MACHINE)
    assert planning.questions == []
