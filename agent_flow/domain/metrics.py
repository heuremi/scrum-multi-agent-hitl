from dataclasses import dataclass

from agent_flow.domain.agent_run import CodeChanges, Usage
from agent_flow.domain.records import AGENT_RUN, HUMAN_ANSWER, HUMAN_REVIEW, Record

USAGE_FIELDS = ("input_tokens", "output_tokens", "reasoning_tokens", "cache_read_tokens", "cache_write_tokens")


@dataclass(frozen=True)
class DevelopmentMetrics:
    """The metrics of one development of a task, calculated from its records.

    plan_approved and code_approved are None when the development did not reach that review; rework_ratio, when the
    Developer wrote no lines with its tools.
    """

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
class DevelopmentSummary:
    """The metrics of every finished development; a rate is None while nothing reached its review."""

    developments: int
    plans_reviewed: int
    unapproved_plan_rate: float | None
    code_reviewed: int
    code_acceptance_rate: float | None


def development_metrics(records: list[Record]) -> DevelopmentMetrics:
    return DevelopmentMetrics(
        tokens=tokens(records),
        duration_s=duration(records),
        human_clarifications=human_clarifications(records),
        human_revision_cost=rejected_reviews(records, "code"),
        plan_approved=approved(records, "plan"),
        code_approved=approved(records, "code"),
        rework_ratio=rework_ratio(records),
        files_changed_by_commands=sum(changes["files_changed_by_commands"] for changes in code_changes(records)),
    )


def development_summary(developments: list[DevelopmentMetrics]) -> DevelopmentSummary:
    plans = [metrics.plan_approved for metrics in developments if metrics.plan_approved is not None]
    code = [metrics.code_approved for metrics in developments if metrics.code_approved is not None]
    return DevelopmentSummary(
        developments=len(developments),
        plans_reviewed=len(plans),
        unapproved_plan_rate=rate(plans.count(False), len(plans)),
        code_reviewed=len(code),
        code_acceptance_rate=rate(code.count(True), len(code)),
    )


def tokens(records: list[Record]) -> Usage:
    total = dict.fromkeys(USAGE_FIELDS, 0)
    for run in of_kind(records, AGENT_RUN):
        usage = run.get("usage") or {}
        for field in USAGE_FIELDS:
            total[field] += usage.get(field, 0)
    return total


def duration(records: list[Record]) -> float:
    return round(sum(run["duration_s"] for run in of_kind(records, AGENT_RUN)), 3)


def rework_ratio(records: list[Record]) -> float | None:
    """The share of the lines written in each run that were not in its diff at the end: rewritten or discarded."""
    runs = code_changes(records)
    written = sum(changes["written_lines"] for changes in runs)
    reworked = sum(max(0, changes["written_lines"] - changes["delivered_lines"]) for changes in runs)
    return rate(reworked, written)


def code_changes(records: list[Record]) -> list[CodeChanges]:
    return [run["changes"] for run in of_kind(records, AGENT_RUN) if run.get("changes")]


def human_clarifications(records: list[Record]) -> int:
    """The questions the agents asked the humans because they lacked information; the reviews do not count."""
    return sum(len(record.get("questions", [])) for record in records if record["kind"] in (AGENT_RUN, HUMAN_ANSWER))


def rejected_reviews(records: list[Record], stage: str) -> int:
    return sum(not review["approved"] for review in reviews(records, stage))


def approved(records: list[Record], stage: str) -> bool | None:
    stage_reviews = reviews(records, stage)
    return any(review["approved"] for review in stage_reviews) if stage_reviews else None


def reviews(records: list[Record], stage: str) -> list[Record]:
    return [review for review in of_kind(records, HUMAN_REVIEW) if review["stage"] == stage]


def of_kind(records: list[Record], kind: str) -> list[Record]:
    return [record for record in records if record["kind"] == kind]


def rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None
