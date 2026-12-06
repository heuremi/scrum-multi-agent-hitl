from datetime import date, datetime, timedelta

from agent_flow.domain.metrics.burndown import sprint_burndown_metrics
from tests.unit.domain.metrics.records import proposal, review, tasks


def publish(stories, problems=()):
    return proposal("developer", "publish", 1, {"sprint_id": "42", "stories": stories}, problems=problems)


def code_approved(day):
    return {**review("code", True), "at": datetime(day.year, day.month, day.day, 12).astimezone().isoformat()}


def pull_request_checked(day, verdict):
    at = datetime(day.year, day.month, day.day, 12).astimezone().isoformat()
    return {"kind": "pull_request_check", "at": at, "pull_request": "https://github.com/acme/app/pull/1", "verdict": verdict}


SPRINT_PLANNING = [
    tasks(1, "S-1", [4, 3]),
    review("tasks", False),
    tasks(2, "S-1", [4, 5]),
    review("tasks", True),
    tasks(1, "S-2", [2.5]),
    review("tasks", True),
    publish({"S-1": ["T-1"]}, problems=["Write the keys of every story."]),
    publish({"S-1": ["T-1", "T-2"], "S-2": ["T-3"]}),
]


def test_the_burndown_burns_the_hours_of_each_task_on_the_day_its_code_was_approved():
    developments = {
        "T-1": [review("plan", True), review("code", False), code_approved(date(2026, 12, 3))],
        "T-3": [code_approved(date(2026, 12, 10))],
    }

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 5))

    assert (metrics.total_hours, metrics.tasks, metrics.completed_tasks, metrics.completion_rate) == (11.5, 3, 1, 0.333)
    assert [day.day for day in metrics.burndown] == [date(2026, 12, 2) + timedelta(days=offset) for offset in range(8)]
    assert [day.ideal for day in metrics.burndown] == [11.5, 9.857, 8.214, 6.571, 4.929, 3.286, 1.643, 0.0]
    assert [day.remaining for day in metrics.burndown] == [11.5, 7.5, 7.5, 7.5, None, None, None, None]


def test_a_task_burns_on_the_day_a_check_found_its_pull_request_merged():
    developments = {"T-1": [code_approved(date(2026, 12, 3)), pull_request_checked(date(2026, 12, 4), "pending"),
                            pull_request_checked(date(2026, 12, 6), "approved")]}

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 9))

    assert [day.remaining for day in metrics.burndown] == [11.5, 11.5, 11.5, 11.5, 7.5, 7.5, 7.5, 7.5]
    assert metrics.completed_tasks == 1


def test_a_pull_request_merged_without_approval_burns_too():
    developments = {"T-3": [code_approved(date(2026, 12, 3)), pull_request_checked(date(2026, 12, 5), "merged_without_approval")]}

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 6), date(2026, 12, 6))

    assert [day.remaining for day in metrics.burndown] == [11.5, 11.5, 11.5, 9.0, 9.0]


def test_a_pull_request_found_merged_after_the_sprint_does_not_complete_the_task():
    developments = {"T-1": [code_approved(date(2026, 12, 3)), pull_request_checked(date(2026, 12, 10), "approved")]}

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 9))

    assert (metrics.completed_tasks, metrics.burndown[-1].remaining) == (0, 11.5)


def test_a_story_whose_keys_do_not_match_its_tasks_splits_its_hours_evenly():
    planning = [tasks(1, "S-1", [4, 6]), review("tasks", True), publish({"S-1": ["T-1", "T-2", "T-3"]})]
    developments = {"T-1": [code_approved(date(2026, 12, 3))]}

    metrics = sprint_burndown_metrics(planning, developments, date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 3))

    assert metrics.total_hours == 10.0
    assert [day.remaining for day in metrics.burndown] == [10.0, 6.667]


def test_a_sprint_with_every_task_done_has_no_hours_left():
    planning = [tasks(1, "S-1", [0.1, 0.2]), review("tasks", True), publish({"S-1": ["T-1", "T-2"]})]
    developments = {key: [code_approved(date(2026, 12, 2))] for key in ("T-1", "T-2")}

    metrics = sprint_burndown_metrics(planning, developments, date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 3))

    assert [str(day.remaining) for day in metrics.burndown] == ["0.0", "0.0"]


def test_only_the_sprint_tasks_with_a_dated_approval_count_as_completed():
    developments = {"T-2": [], "T-9": [code_approved(date(2026, 12, 3))]}

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 4), date(2026, 12, 4))

    assert (metrics.completed_tasks, metrics.completion_rate) == (0, 0.0)
    assert [day.remaining for day in metrics.burndown] == [11.5, 11.5, 11.5]


def test_a_sprint_without_a_publication_has_no_tasks():
    metrics = sprint_burndown_metrics([], {}, date(2026, 12, 2), date(2026, 12, 4), date(2026, 12, 2))

    assert (metrics.total_hours, metrics.tasks, metrics.completion_rate) == (0, 0, None)
    assert [(day.ideal, day.remaining) for day in metrics.burndown] == [(0, 0), (0, None), (0, None)]
