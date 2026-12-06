from enum import StrEnum


class PullRequestVerdict(StrEnum):
    """What a check of the task's pull request found."""

    APPROVED = "approved"
    MERGED_WITHOUT_APPROVAL = "merged_without_approval"
    CHANGES_REQUESTED = "changes_requested"
    CLOSED = "closed"
    PENDING = "pending"


# The verdicts that complete the task: its pull request is merged.
MERGED = frozenset({PullRequestVerdict.APPROVED, PullRequestVerdict.MERGED_WITHOUT_APPROVAL})
