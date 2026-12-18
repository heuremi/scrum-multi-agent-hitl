from dataclasses import dataclass
from enum import StrEnum


class PullRequestVerdict(StrEnum):
    """What a check of the task's pull request found."""

    APPROVED = "approved"
    MERGED_WITHOUT_APPROVAL = "merged_without_approval"
    CHANGES_REQUESTED = "changes_requested"
    CLOSED = "closed"
    PENDING = "pending"
    UNKNOWN = "unknown"  # the pull request could not be read: nothing is known about it


# The verdicts that complete the task: its pull request is merged.
MERGED = frozenset({PullRequestVerdict.APPROVED, PullRequestVerdict.MERGED_WITHOUT_APPROVAL})

# Why a pull request is still pending.
NO_REVIEWS = "Nobody has reviewed it yet."
ONLY_COMMENTS = "Its reviews only comment: nobody approved it or requested changes."
OLD_CHANGES = "Changes were requested on an older commit: it has to be reviewed again."
NOT_MERGED = "It was approved but it is not merged yet."
DRAFT = "It is still a draft: mark it ready for review."


class ReviewState(StrEnum):
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    COMMENTED = "commented"
    DISMISSED = "dismissed"
    PENDING = "pending"


# Only these replace a reviewer's earlier decision; comments, dismissed and unsent reviews do not.
DECISIVE = frozenset({ReviewState.APPROVED, ReviewState.CHANGES_REQUESTED})


@dataclass(frozen=True)
class Review:
    reviewer: str
    state: ReviewState
    commit: str  # the commit the review was made on
    submitted_at: str
    body: str = ""


@dataclass(frozen=True)
class PullRequestState:
    address: str
    open: bool
    merged: bool
    head_commit: str
    reviews: tuple[Review, ...] = ()
    draft: bool = False


@dataclass(frozen=True)
class Decision:
    verdict: PullRequestVerdict
    reason: str = ""  # why it is pending


def decide(state: PullRequestState) -> Decision:
    current = current_reviews(state)
    approved = any(review.state == ReviewState.APPROVED for review in current)
    if state.merged:
        return Decision(PullRequestVerdict.APPROVED if approved else PullRequestVerdict.MERGED_WITHOUT_APPROVAL)
    if not state.open:
        return Decision(PullRequestVerdict.CLOSED)
    if changes_on_head(state):
        return Decision(PullRequestVerdict.CHANGES_REQUESTED)
    return Decision(PullRequestVerdict.PENDING, pending_reason(state, current, approved))


def requested_changes(state: PullRequestState) -> str:
    """The changes the reviewers still ask for on the latest commit, one line per reviewer."""
    return "\n".join(f"{review.reviewer}: {review.body}" for review in changes_on_head(state))


def current_reviews(state: PullRequestState) -> list[Review]:
    """The last decisive review of each reviewer."""
    latest: dict[str, Review] = {}
    for review in sorted(state.reviews, key=lambda review: review.submitted_at):
        if review.state in DECISIVE:
            latest[review.reviewer] = review
    return list(latest.values())


def changes_on_head(state: PullRequestState) -> list[Review]:
    return [
        review
        for review in current_reviews(state)
        if review.state == ReviewState.CHANGES_REQUESTED and review.commit == state.head_commit
    ]


def pending_reason(state: PullRequestState, current: list[Review], approved: bool) -> str:
    if state.draft:
        return DRAFT
    if approved:
        return NOT_MERGED
    if current:
        return OLD_CHANGES
    return ONLY_COMMENTS if state.reviews else NO_REVIEWS


def delivery_problem(pull_request: PullRequestState | None, branch: str, head_commit: str, uncommitted: str) -> str:
    """Why the work is not delivered; "" when an open pull request has the latest commit and nothing is left."""
    if pull_request is None:
        return f"No open pull request was found for the branch {branch}."
    if pull_request.head_commit != head_commit:
        return (
            f"The pull request {pull_request.address} does not have the latest commit ({head_commit[:7]}):"
            " the push did not reach it."
        )
    if uncommitted:
        return f"Some changes were not committed:\n{uncommitted}"
    return ""
