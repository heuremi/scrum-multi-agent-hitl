from dataclasses import dataclass

from agent_flow.domain.agent_run import CodeChanges, Usage
from agent_flow.domain.metrics.common import (
    USAGE_FIELDS,
    approved,
    duration,
    human_clarifications,
    of_kind,
    rate,
    reviews,
    tokens,
)
from agent_flow.domain.records import AGENT_RUN, Record


@dataclass(frozen=True)
class TaskMetrics:
    """The metrics of a task, summed over every finished development of it.

    plan_approved and code_approved say whether any of its developments approved them, None when none reached that
    review; rework_ratio is None when the Developer wrote no lines with its tools.
    """

    developments: int
    tokens: Usage
    duration_s: float
    human_clarifications: int
    human_revision_cost: int
    plan_approved: bool | None
    code_approved: bool | None
    rework_ratio: float | None
    files_changed_by_commands: int

    @property
    def total_tokens(self) -> int:
        return sum(self.tokens.values())


@dataclass(frozen=True)
class TaskSummary:
    """The metrics of every task with a finished development; a rate is None while no task reached its review."""

    tasks: int
    developments: int
    plans_reviewed: int
    unapproved_plan_rate: float | None
    code_reviewed: int
    code_acceptance_rate: float | None
    tokens: Usage
    duration_s: float
    human_clarifications: int

    @property
    def total_tokens(self) -> int:
        return sum(self.tokens.values())


def task_metrics(developments: list[list[Record]]) -> TaskMetrics:
    """From the records of each finished development of the task."""
    records = [record for development in developments for record in development]
    return TaskMetrics(
        developments=len(developments),
        tokens=tokens(records),
        duration_s=duration(records),
        human_clarifications=human_clarifications(records),
        human_revision_cost=rejected_reviews(records, "code"),
        plan_approved=approved(records, "plan"),
        code_approved=approved(records, "code"),
        rework_ratio=rework_ratio(records),
        files_changed_by_commands=sum(changes["files_changed_by_commands"] for changes in code_changes(records)),
    )


def task_summary(tasks: list[TaskMetrics]) -> TaskSummary:
    plans = [metrics.plan_approved for metrics in tasks if metrics.plan_approved is not None]
    code = [metrics.code_approved for metrics in tasks if metrics.code_approved is not None]
    return TaskSummary(
        tasks=len(tasks),
        developments=sum(metrics.developments for metrics in tasks),
        plans_reviewed=len(plans),
        unapproved_plan_rate=rate(plans.count(False), len(plans)),
        code_reviewed=len(code),
        code_acceptance_rate=rate(code.count(True), len(code)),
        tokens={field: sum(metrics.tokens.get(field, 0) for metrics in tasks) for field in USAGE_FIELDS},
        duration_s=round(sum(metrics.duration_s for metrics in tasks), 3),
        human_clarifications=sum(metrics.human_clarifications for metrics in tasks),
    )


def rework_ratio(records: list[Record]) -> float | None:
    """The share of the lines the Developer wrote that it rewrote or discarded before delivering them."""
    runs = code_changes(records)
    return rate(sum(changes["reworked_lines"] for changes in runs), sum(changes["written_lines"] for changes in runs))


def code_changes(records: list[Record]) -> list[CodeChanges]:
    return [run["changes"] for run in of_kind(records, AGENT_RUN) if run.get("changes")]


def rejected_reviews(records: list[Record], stage: str) -> int:
    return sum(not review["approved"] for review in reviews(records, stage))
