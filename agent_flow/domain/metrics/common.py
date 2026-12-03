from agent_flow.domain.agent_run import Usage
from agent_flow.domain.records import AGENT_PROPOSAL, AGENT_RUN, HUMAN_ANSWER, HUMAN_REVIEW, Record

USAGE_FIELDS = ("input_tokens", "output_tokens", "reasoning_tokens", "cache_read_tokens", "cache_write_tokens")


def proposals(records: list[Record], step: str) -> list[Record]:
    return [proposal for proposal in of_kind(records, AGENT_PROPOSAL) if proposal["step"] == step]


def tokens(records: list[Record]) -> Usage:
    total = dict.fromkeys(USAGE_FIELDS, 0)
    for run in of_kind(records, AGENT_RUN):
        usage = run.get("usage") or {}
        for field in USAGE_FIELDS:
            total[field] += usage.get(field, 0)
    return total


def duration(records: list[Record]) -> float:
    return round(sum(run["duration_s"] for run in of_kind(records, AGENT_RUN)), 3)


def human_clarifications(records: list[Record]) -> int:
    """The questions the agents asked the humans because they lacked information; the reviews do not count."""
    return sum(len(record.get("questions", [])) for record in records if record["kind"] in (AGENT_RUN, HUMAN_ANSWER))


def approved(records: list[Record], stage: str) -> bool | None:
    stage_reviews = reviews(records, stage)
    return any(review["approved"] for review in stage_reviews) if stage_reviews else None


def reviews(records: list[Record], stage: str) -> list[Record]:
    return [review for review in of_kind(records, HUMAN_REVIEW) if review["stage"] == stage]


def of_kind(records: list[Record], kind: str) -> list[Record]:
    return [record for record in records if record["kind"] == kind]


def rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None
