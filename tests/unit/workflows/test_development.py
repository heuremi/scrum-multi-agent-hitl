from dataclasses import replace
from unittest.mock import ANY

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent_flow.application.ports import PullRequestUnreadable, StoryTrackerError
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMMIT_FAILED, COMPLETED, PLAN_LIMIT_REACHED, PULL_REQUEST_CLOSED
from agent_flow.domain.pull_request import NO_REVIEWS
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import (
    build_development_graph,
    initial_development_state,
)
from tests.fakes import (
    PULL_REQUEST,
    FakeChatModel,
    FakeDeveloper,
    FakePullRequests,
    FakeTaskTracker,
    FakeWorkdir,
    changes_requested_pull_request,
    closed_pull_request,
    merged_pull_request,
    open_pull_request,
)
from tests.helpers import run_with_replies

LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = AgentResult(True, "", session="s", pending_questions=[LANGUAGE])
APPROVED_AND_REVIEWED = ["yes", "yes", "reviewed"]  # the plan, the code, then the pull request was reviewed


BRANCH = "feat/SCRUM-1"


def build(developer, max_iterations=3, max_questions=4, pull_requests=None, tracker=None, workdir=None):
    classifier = FakeChatModel(default="CHANGES")
    return build_development_graph(
        developer,
        classifier,
        max_iterations,
        checkpointer=InMemorySaver(),
        max_questions=max_questions,
        pull_requests=pull_requests or FakePullRequests(),
        tracker=tracker or FakeTaskTracker(),
        workdir=workdir or FakeWorkdir(branch=BRANCH),
        settle_seconds=0,
    )


def checks(result):
    return [record["verdict"] for record in result["records"] if record["kind"] == "pull_request_check"]


def actions(developer):
    return [call[0] for call in developer.calls]


def step(record):
    return record["kind"], record.get("action") or record.get("stage") or record["kind"]


def test_approved_plan_and_code_are_delivered_reviewed_and_recorded():
    developer = FakeDeveloper()

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED
    assert actions(developer) == ["plan", "code", "commit", "move_to_done"]
    assert [step(record) for record in result["records"]] == [
        ("agent_run", "plan"),
        ("human_review", "plan"),
        ("agent_run", "code"),
        ("human_review", "code"),
        ("agent_run", "commit"),
        ("pull_request_check", "pull_request_check"),
        ("agent_run", "move_to_done"),
    ]


def test_a_delivery_without_pull_request_does_not_complete_the_development():
    developer = FakeDeveloper(commit=AgentResult(False, "git push: Authentication failed"))
    pull_requests = FakePullRequests(found=[None])

    result, _ = run_with_replies(build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert result["outcome"] == COMMIT_FAILED
    assert "not delivered in a pull request" in result["summary"] and "Authentication failed" in result["summary"]
    assert f"No open pull request was found for the branch {BRANCH}." in result["summary"]
    assert result["pull_request"] is None
    assert result["records"][-1]["success"] is False
    assert pull_requests.lookups == [("https://github.com/acme/app.git", BRANCH)]


def test_a_delivery_cut_after_opening_the_pull_request_goes_to_its_review():
    """SCRUM-10 of team 1: the Developer opened the pull request and was cut before it could say so."""
    cut = AgentResult(False, "OpenCode did not finish within 300 seconds.")

    result, shown = run_with_replies(
        build(FakeDeveloper(commit=cut)), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED
    )

    assert PULL_REQUEST in shown[2] and "did not finish the delivery" in shown[2]
    assert "OpenCode did not finish within 300 seconds." in shown[2]
    assert result["outcome"] == COMPLETED and result["pull_request"] == PULL_REQUEST


def test_a_delivery_cut_in_a_later_round_says_so():
    cut = AgentResult(False, "OpenCode did not finish within 300 seconds.")
    pull_requests = FakePullRequests([changes_requested_pull_request(), merged_pull_request()])
    replies = ["yes", "yes", "reviewed", "yes", "reviewed"]

    result, shown = run_with_replies(
        build(FakeDeveloper(commit=["Committed.", cut]), pull_requests=pull_requests), initial_development_state("SCRUM-1"), replies
    )

    assert "did not finish the delivery" in shown[4] and "pushed to the same pull request" in shown[4]
    assert "did not finish the delivery" not in shown[2]
    assert result["outcome"] == COMPLETED


def test_a_pull_request_that_has_not_caught_up_with_the_push_is_looked_for_again():
    """GitHub can show the previous commit for a few seconds after a push."""
    behind = replace(open_pull_request(), head_commit="c1")
    pull_requests = FakePullRequests(found=[behind, behind, open_pull_request()])

    result, shown = run_with_replies(
        build(FakeDeveloper(), pull_requests=pull_requests), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED
    )

    assert len(pull_requests.lookups) == 3 and PULL_REQUEST in shown[2] and result["outcome"] == COMPLETED


def test_a_stale_pull_request_is_not_a_delivery():
    """After a round of requested changes the pull request is open with the previous commit."""
    workdir = FakeWorkdir(branch=BRANCH, head="c3d4e5f6")

    pull_requests = FakePullRequests()

    result, _ = run_with_replies(
        build(FakeDeveloper(), pull_requests=pull_requests, workdir=workdir), initial_development_state("SCRUM-1"), ["yes", "yes"]
    )

    assert result["outcome"] == COMMIT_FAILED and "does not have the latest commit (c3d4e5f)" in result["summary"]
    assert len(pull_requests.lookups) == 3  # it was given time to catch up


def test_uncommitted_changes_are_not_a_delivery():
    workdir = FakeWorkdir(branch=BRANCH, changes=" M app.py")

    result, _ = run_with_replies(build(FakeDeveloper(), workdir=workdir), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert result["outcome"] == COMMIT_FAILED and "Some changes were not committed:\n M app.py" in result["summary"]


def test_without_a_branch_nothing_is_looked_up():
    pull_requests = FakePullRequests()

    result, _ = run_with_replies(
        build(FakeDeveloper(), pull_requests=pull_requests, workdir=FakeWorkdir(branch="")),
        initial_development_state("SCRUM-1"),
        ["yes", "yes"],
    )

    assert result["outcome"] == COMMIT_FAILED and "not on a branch" in result["summary"]
    assert pull_requests.lookups == []


def test_a_lookup_that_cannot_read_github_waits_with_a_clear_error():
    unreadable = PullRequestUnreadable("GITHUB_PAT is not set in .env: add it and restart the app.")
    developer = FakeDeveloper()
    pull_requests = FakePullRequests(found=[unreadable, open_pull_request()])

    result, shown = run_with_replies(
        build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), ["yes", "yes", "again", "reviewed"]
    )

    assert "Could not look for the pull request" in shown[2] and "GITHUB_PAT is not set in .env" in shown[2]
    assert PULL_REQUEST in shown[3] and result["outcome"] == COMPLETED
    assert len(pull_requests.lookups) == 2 and [call[0] for call in developer.calls].count("commit") == 1


def test_the_pull_request_is_kept_and_shown_first_in_the_summary():
    result, _ = run_with_replies(build(FakeDeveloper()), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED and result["pull_request"] == PULL_REQUEST
    assert result["summary"] == f"The pull request was approved and merged: {PULL_REQUEST}. The task is done."


def test_plan_feedback_goes_back_to_the_developer():
    developer = FakeDeveloper()

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["add tests", *APPROVED_AND_REVIEWED])

    assert developer.calls[1] == ("plan", "SCRUM-1", "add tests")
    assert result["outcome"] == COMPLETED


def test_plan_limit_reached():
    replies = ["change it", "change it again"]

    result, _ = run_with_replies(build(FakeDeveloper(), max_iterations=2), initial_development_state("SCRUM-1"), replies)

    assert result["outcome"] == PLAN_LIMIT_REACHED
    assert "not approved after 2 tries" in result["summary"]


def test_the_developer_questions_are_recorded_with_its_run():
    plan = AgentResult(success=True, output="The plan.", questions=["Which database?", "Is login required?"])

    result, _ = run_with_replies(build(FakeDeveloper(plan=plan)), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    runs = [record for record in result["records"] if record["kind"] == "agent_run"]
    assert [(record["action"], record["questions"]) for record in runs] == [
        ("plan", ["Which database?", "Is login required?"]),
        ("code", []),
        ("commit", []),
        ("move_to_done", []),
    ]


def test_the_developer_asks_waits_and_goes_on_with_the_answers_in_the_same_attempt():
    developer = FakeDeveloper(plan=[ASKS, "The plan."])

    result, shown = run_with_replies(build(developer), initial_development_state("SCRUM-1"), [[PYTHON], *APPROVED_AND_REVIEWED])

    assert shown[0] == {"questions": [LANGUAGE]}
    assert developer.continued[1] == (
        "plan", "s", [{"question": "Which language?", "answer": "Python", "unknown": False, "at": ANY}], 3
    )
    assert result["plan_iterations"] == 1 and result["outcome"] == COMPLETED
    kinds = [(r["kind"], r.get("action") or r.get("stage")) for r in result["records"]][:4]
    assert kinds == [("agent_run", "plan"), ("human_answer", None), ("agent_run", "plan"), ("human_review", "plan")]


def test_the_coder_can_ask_too():
    developer = FakeDeveloper(code=[ASKS, "The code."])

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["yes", [PYTHON], "yes", "reviewed"])

    assert result["code_iterations"] == 1 and result["outcome"] == COMPLETED


def test_after_the_last_question_the_step_goes_on_without_questions_left():
    developer = FakeDeveloper(plan=[ASKS, "The plan."])

    run_with_replies(build(developer, max_questions=1), initial_development_state("SCRUM-1"), [[PYTHON], *APPROVED_AND_REVIEWED])

    assert [left for *_, left in developer.continued[:2]] == [1, 0]


def test_a_failed_continuation_goes_to_the_review_and_the_next_attempt_starts_clean():
    failed = AgentResult(False, "OpenCode failed.", session="s")
    developer = FakeDeveloper(plan=[ASKS, failed, "The plan."])

    result, shown = run_with_replies(
        build(developer), initial_development_state("SCRUM-1"), [[PYTHON], "try again", *APPROVED_AND_REVIEWED]
    )

    assert "OpenCode failed." in shown[1]
    assert developer.continued[2] == ("plan", "s", [], 4)  # a new attempt: no answers, all the questions again


def test_without_questions_allowed_the_developer_gets_none():
    developer = FakeDeveloper()

    run_with_replies(build(developer, max_questions=0), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert {left for *_, left in developer.continued} == {0}


def test_the_development_waits_for_the_pull_request_review_with_its_address():
    result, shown = run_with_replies(build(FakeDeveloper()), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert PULL_REQUEST in shown[2] and "Reply when it has been reviewed" in shown[2]
    assert checks(result) == ["approved"]


def test_a_merged_pull_request_completes_the_task_whatever_the_developer_writes():
    """SCRUM-9 of team 1: the Developer answered in Spanish, without the line the app used to look for."""
    developer = FakeDeveloper(done="Revisión del pull request: mergeado sin aprobación")
    pull_requests = FakePullRequests([merged_pull_request(approved=False)])

    result, _ = run_with_replies(
        build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED
    )

    assert result["outcome"] == COMPLETED and "merged without an approval" in result["summary"]
    assert checks(result) == ["merged_without_approval"]
    assert pull_requests.reads == [PULL_REQUEST]


def test_a_pending_pull_request_waits_without_running_the_developer():
    developer = FakeDeveloper()
    pull_requests = FakePullRequests([open_pull_request(), merged_pull_request()])

    result, shown = run_with_replies(
        build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), [*APPROVED_AND_REVIEWED, "reviewed"]
    )

    assert "not ready yet" in shown[3] and NO_REVIEWS in shown[3]
    assert actions(developer) == ["plan", "code", "commit", "move_to_done"]
    assert checks(result) == ["pending", "approved"] and result["outcome"] == COMPLETED


def test_a_closed_pull_request_ends_without_running_the_developer():
    developer = FakeDeveloper()
    pull_requests = FakePullRequests([closed_pull_request()])

    result, _ = run_with_replies(
        build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED
    )

    assert result["outcome"] == PULL_REQUEST_CLOSED
    assert result["summary"].startswith(f"The pull request was closed without merging: {PULL_REQUEST}.")
    assert actions(developer) == ["plan", "code", "commit"]


def test_requested_changes_go_back_to_the_coder_with_the_developers_list():
    developer = FakeDeveloper(changes="Rename foo to bar.")
    pull_requests = FakePullRequests([changes_requested_pull_request(), merged_pull_request()])
    replies = ["yes", "yes", "reviewed", "yes", "reviewed"]

    result, shown = run_with_replies(build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), replies)

    assert actions(developer) == ["plan", "code", "commit", "list_requested_changes", "code", "commit", "move_to_done"]
    assert developer.calls[4] == ("code", "SCRUM-1", "Rename foo to bar.")
    assert "pushed to the same pull request" in shown[4] and result["outcome"] == COMPLETED


@pytest.mark.parametrize("developer", [
    FakeDeveloper(changes=AgentResult(False, "OpenCode did not finish within 300 seconds.")),
    FakeDeveloper(changes=""),
    FakeDeveloper(fail_once="list_requested_changes"),
])
def test_requested_changes_fall_back_to_the_reviews_when_the_developer_fails(developer):
    pull_requests = FakePullRequests([changes_requested_pull_request("Rename foo"), merged_pull_request()])
    replies = ["yes", "yes", "reviewed", "yes", "reviewed"]

    result, _ = run_with_replies(build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), replies)

    assert [call for call in developer.calls if call[0] == "code"][1] == ("code", "SCRUM-1", "ana: Rename foo")
    assert result["outcome"] == COMPLETED


def test_a_pull_request_round_starts_the_code_reviews_again():
    pull_requests = FakePullRequests([changes_requested_pull_request(), merged_pull_request()])
    replies = ["yes", "change x", "yes", "reviewed", "change y", "yes", "reviewed"]

    result, _ = run_with_replies(
        build(FakeDeveloper(), max_iterations=2, pull_requests=pull_requests), initial_development_state("SCRUM-1"), replies
    )

    assert result["outcome"] == COMPLETED


def test_an_unreadable_pull_request_waits_with_a_clear_error():
    unreadable = PullRequestUnreadable("GITHUB_PAT is not set in .env: add it and restart the app.")
    developer = FakeDeveloper()
    pull_requests = FakePullRequests([unreadable, merged_pull_request()])

    result, shown = run_with_replies(
        build(developer, pull_requests=pull_requests), initial_development_state("SCRUM-1"), [*APPROVED_AND_REVIEWED, "reviewed"]
    )

    assert "Could not read the pull request" in shown[3] and "GITHUB_PAT is not set in .env" in shown[3]
    assert "not ready yet" not in shown[3]
    assert checks(result) == ["unknown", "approved"] and result["outcome"] == COMPLETED
    assert actions(developer) == ["plan", "code", "commit", "move_to_done"]


@pytest.mark.parametrize("done, warning", [
    (False, "WARNING: the task is not done in Jira yet"),
    (StoryTrackerError("Jira is down"), "WARNING: could not check the task in Jira (Jira is down)"),
    (KeyError("fields"), "WARNING: could not check the task in Jira"),
])
def test_the_summary_warns_when_the_task_is_not_done_in_the_tracker(done, warning):
    tracker = FakeTaskTracker(done)

    result, _ = run_with_replies(build(FakeDeveloper(), tracker=tracker), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED and warning in result["summary"]
    assert tracker.asked == ["SCRUM-1"]


def test_a_developer_that_fails_to_move_the_task_still_completes_it():
    developer = FakeDeveloper(done=AgentResult(False, "OpenCode did not finish within 300 seconds."))

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED and checks(result) == ["approved"]
    assert result["records"][-1]["success"] is False


def test_a_developer_that_cannot_run_to_move_the_task_still_completes_it():
    developer = FakeDeveloper(fail_once="move_to_done")

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED and checks(result) == ["approved"]
    assert result["records"][-1]["kind"] == "pull_request_check"


def test_a_development_waiting_with_the_old_check_still_finishes():
    """A development saved while it waited, with the verdict and the text of the check the Developer used to do."""
    graph = build(FakeDeveloper(), pull_requests=FakePullRequests([merged_pull_request(approved=False)]))
    config = {"configurable": {"thread_id": "saved"}}
    saved = {
        **initial_development_state("SCRUM-1"),
        "pull_request": PULL_REQUEST,
        "pull_request_verdict": "pending",
        "pull_request_check": "Revisión del pull request: mergeado sin aprobación",
    }
    graph.update_state(config, saved, as_node="find_pull_request")  # the next step is the pause, as in a saved one

    waiting = graph.invoke(None, config)
    result = graph.invoke(Command(resume="reviewed"), config)

    assert "Revisión del pull request" in waiting["__interrupt__"][0].value
    assert result["outcome"] == COMPLETED and checks(result) == ["merged_without_approval"]


def test_a_development_started_before_the_pull_request_review_still_waits_for_it():
    old_state = {key: value for key, value in initial_development_state("SCRUM-1").items()
                 if key not in ("pull_request", "pull_request_verdict", "pull_request_check")}

    result, shown = run_with_replies(build(FakeDeveloper()), old_state, APPROVED_AND_REVIEWED)

    assert PULL_REQUEST in shown[2] and result["outcome"] == COMPLETED
