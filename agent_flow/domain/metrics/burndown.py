from dataclasses import dataclass
from datetime import date, datetime, timedelta

from agent_flow.domain.metrics.common import of_kind, proposals, rate, reviews
from agent_flow.domain.metrics.planning import PUBLISH, reviewed_task_proposals
from agent_flow.domain.pull_request import MERGED
from agent_flow.domain.records import PULL_REQUEST_CHECK, Record


@dataclass(frozen=True)
class BurndownDay:
    """The hours of the sprint's tasks left on a day: ideal falls evenly to 0, remaining is None on days still to come."""

    day: date
    ideal: float
    remaining: float | None


@dataclass(frozen=True)
class SprintBurndownMetrics:
    """The burndown of the hours of the published tasks of a sprint, and how many of its tasks were completed.

    A task counts as completed when the human approved the code of its development by the sprint's last day; it burns
    its hours on that day. completion_rate is None while the sprint has no tasks.
    """

    start: date
    end: date
    total_hours: float
    tasks: int
    completed_tasks: int
    completion_rate: float | None
    burndown: list[BurndownDay]


def sprint_burndown_metrics(
    planning_records: list[Record], development_records: dict[str, list[Record]], start: date, end: date, today: date
) -> SprintBurndownMetrics:
    """From the records of the sprint's planning and of the completed development of each task, by task key."""
    hours = published_task_hours(planning_records)
    total = round(sum(hours.values()), 3)
    finished_on = {key: completed_on(records) for key, records in development_records.items() if key in hours}
    completed = {key: on for key, on in finished_on.items() if on is not None and on <= end}
    days = (end - start).days
    burndown = []
    for offset in range(days + 1):
        day = start + timedelta(days=offset)
        burned = {key for key, on in completed.items() if on <= day}
        left = sum((task_hours for key, task_hours in hours.items() if key not in burned), 0.0)
        burndown.append(
            BurndownDay(
                day=day,
                ideal=round(total * (1 - offset / days), 3) if days else 0.0,
                remaining=round(left, 3) if day <= today else None,
            )
        )
    return SprintBurndownMetrics(
        start=start,
        end=end,
        total_hours=total,
        tasks=len(hours),
        completed_tasks=len(completed),
        completion_rate=rate(len(completed), len(hours)),
        burndown=burndown,
    )


def published_task_hours(records: list[Record]) -> dict[str, float]:
    """The hours of each task the Developer published, by its key in the tracker.

    The keys of a story pair by position with the tasks the human approved for it; when their numbers differ, the
    story's hours are split evenly among its keys.
    """
    published = [proposal["proposal"] for proposal in proposals(records, PUBLISH) if not proposal["problems"]]
    if not published:
        return {}
    approved_hours = {story: hours for story, hours, approved_tasks in reviewed_task_proposals(records) if approved_tasks}
    task_hours_by_key = {}
    for story, keys in published[-1].get("stories", {}).items():
        if not keys:
            continue
        hours = approved_hours.get(story, [])
        if len(hours) != len(keys):
            hours = [sum(hours) / len(keys)] * len(keys)
        task_hours_by_key.update(zip(keys, hours))
    return task_hours_by_key


def completed_on(records: list[Record]) -> date | None:
    """The local day a check found the development's pull request merged; without such a check, the day of the code approval."""
    merged = [check["at"] for check in of_kind(records, PULL_REQUEST_CHECK) if check["verdict"] in MERGED]
    days = merged or [review["at"] for review in reviews(records, "code") if review["approved"]]
    return datetime.fromisoformat(days[-1]).astimezone().date() if days else None
