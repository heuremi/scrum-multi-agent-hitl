from agent_flow.domain.development import Stage
from agent_flow.domain.pull_request import (
    DRAFT,
    MERGED,
    NO_REVIEWS,
    NOT_MERGED,
    OLD_CHANGES,
    ONLY_COMMENTS,
    Decision,
    PullRequestState,
    PullRequestVerdict,
    Review,
    ReviewState,
    decide,
    delivery_problem,
    requested_changes,
)
from agent_flow.domain.records import pull_request_check_record

PR = "https://github.com/acme/app/pull/1"


def test_a_pull_request_check_record_keeps_the_verdict_as_text():
    record = pull_request_check_record("2026-12-05T10:00:00+00:00", PR, PullRequestVerdict.MERGED_WITHOUT_APPROVAL)

    assert record == {
        "kind": "pull_request_check",
        "at": "2026-12-05T10:00:00+00:00",
        "pull_request": PR,
        "verdict": "merged_without_approval",
    }
    assert type(record["verdict"]) is str


def test_only_a_merged_pull_request_completes_the_task():
    assert MERGED == {PullRequestVerdict.APPROVED, PullRequestVerdict.MERGED_WITHOUT_APPROVAL}


def test_the_pull_request_review_is_the_last_stage():
    assert list(Stage) == [Stage.PREPARE_REPO, Stage.PLAN, Stage.CODE, Stage.PULL_REQUEST_REVIEW]


HEAD = "c2"


def review(reviewer, state, commit=HEAD, minute=1, body=""):
    return Review(reviewer, state, commit, f"2026-12-17T10:0{minute}:00Z", body)


def pull_request(*reviews, open=True, merged=False, draft=False):
    return PullRequestState(address=PR, open=open, merged=merged, head_commit=HEAD, reviews=tuple(reviews), draft=draft)


def merged(*reviews):
    return pull_request(*reviews, open=False, merged=True)


def test_merged_with_a_current_approval_is_approved():
    assert decide(merged(review("ana", ReviewState.APPROVED))) == Decision(PullRequestVerdict.APPROVED)


def test_merged_without_any_approval_is_merged_without_approval():
    assert decide(merged(review("ana", ReviewState.COMMENTED))) == Decision(PullRequestVerdict.MERGED_WITHOUT_APPROVAL)


def test_an_approval_followed_by_a_comment_still_counts():
    reviews = [review("ana", ReviewState.APPROVED, minute=1), review("ana", ReviewState.COMMENTED, minute=2)]

    assert decide(merged(*reviews)) == Decision(PullRequestVerdict.APPROVED)


def test_changes_requested_then_approved_counts_as_approved():
    reviews = [review("ana", ReviewState.CHANGES_REQUESTED, minute=1), review("ana", ReviewState.APPROVED, minute=2)]

    assert decide(merged(*reviews)) == Decision(PullRequestVerdict.APPROVED)


def test_an_approval_then_changes_requested_is_not_an_approval():
    reviews = [review("ana", ReviewState.APPROVED, minute=1), review("ana", ReviewState.CHANGES_REQUESTED, minute=2)]

    assert decide(merged(*reviews)) == Decision(PullRequestVerdict.MERGED_WITHOUT_APPROVAL)


def test_a_dismissed_review_does_not_count():
    assert decide(merged(review("ana", ReviewState.DISMISSED))) == Decision(PullRequestVerdict.MERGED_WITHOUT_APPROVAL)


def test_closed_without_merging_is_closed():
    assert decide(pull_request(review("ana", ReviewState.APPROVED), open=False)) == Decision(PullRequestVerdict.CLOSED)


def test_changes_requested_on_the_latest_commit():
    state = pull_request(review("ana", ReviewState.CHANGES_REQUESTED, commit=HEAD))

    assert decide(state) == Decision(PullRequestVerdict.CHANGES_REQUESTED)


def test_changes_requested_on_an_older_commit_is_pending():
    state = pull_request(review("ana", ReviewState.CHANGES_REQUESTED, commit="c1"))

    assert decide(state) == Decision(PullRequestVerdict.PENDING, OLD_CHANGES)


def test_open_without_reviews_is_pending():
    assert decide(pull_request()) == Decision(PullRequestVerdict.PENDING, NO_REVIEWS)


def test_a_draft_is_pending_and_says_so():
    assert decide(pull_request(draft=True)) == Decision(PullRequestVerdict.PENDING, DRAFT)


def test_open_with_only_comments_is_pending():
    state = pull_request(review("ana", ReviewState.COMMENTED), review("bo", ReviewState.PENDING))

    assert decide(state) == Decision(PullRequestVerdict.PENDING, ONLY_COMMENTS)


def test_approved_but_not_merged_is_pending():
    assert decide(pull_request(review("ana", ReviewState.APPROVED))) == Decision(PullRequestVerdict.PENDING, NOT_MERGED)


def test_requested_changes_lists_the_current_requests():
    state = pull_request(
        review("ana", ReviewState.CHANGES_REQUESTED, body="Rename foo"),
        review("bo", ReviewState.APPROVED),
        review("cy", ReviewState.CHANGES_REQUESTED, commit="c1", body="Old request"),
    )

    assert requested_changes(state) == "ana: Rename foo"


def test_unknown_is_not_merged():
    assert PullRequestVerdict.UNKNOWN not in MERGED


def test_delivered_when_the_pull_request_has_the_latest_commit_and_nothing_is_left():
    assert delivery_problem(pull_request(), "feat/x", HEAD, "") == ""


def test_without_pull_request_it_is_not_delivered():
    assert delivery_problem(None, "feat/x", HEAD, "") == "No open pull request was found for the branch feat/x."


def test_a_pull_request_without_the_latest_commit_is_not_delivered():
    """After a round of requested changes the pull request was already open, with the code of the previous round."""
    problem = delivery_problem(pull_request(), "feat/x", "c3d4e5f6a7", "")

    assert problem == f"The pull request {PR} does not have the latest commit (c3d4e5f): the push did not reach it."


def test_uncommitted_changes_are_not_delivered():
    problem = delivery_problem(pull_request(), "feat/x", HEAD, " M app.py")

    assert problem == "Some changes were not committed:\n M app.py"
