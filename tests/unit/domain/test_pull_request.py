from agent_flow.domain.development import Stage
from agent_flow.domain.pull_request import MERGED, PullRequestVerdict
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
