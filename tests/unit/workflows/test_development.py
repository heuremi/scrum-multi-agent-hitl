from unittest.mock import ANY

from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMMIT_FAILED, COMPLETED, PLAN_LIMIT_REACHED, PULL_REQUEST_CLOSED
from agent_flow.domain.pull_request import PullRequestVerdict as V
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import (
    build_development_graph,
    initial_development_state,
)
from tests.fakes import PULL_REQUEST, FakeChatModel, FakeDeveloper
from tests.helpers import run_with_replies

LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = AgentResult(True, "", session="s", pending_questions=[LANGUAGE])
APPROVED_AND_REVIEWED = ["yes", "yes", "reviewed"]  # the plan, the code, then the pull request was reviewed


def build(developer, max_iterations=3, max_questions=4):
    classifier = FakeChatModel(default="CHANGES")
    return build_development_graph(
        developer, classifier, max_iterations, checkpointer=InMemorySaver(), max_questions=max_questions
    )


def step(record):
    return record["kind"], record.get("action") or record.get("stage") or record["kind"]


def test_approved_plan_and_code_are_delivered_reviewed_and_recorded():
    developer = FakeDeveloper()

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED
    assert [call[0] for call in developer.calls] == ["plan", "code", "commit", "check_pull_request"]
    assert [step(record) for record in result["records"]] == [
        ("agent_run", "plan"),
        ("human_review", "plan"),
        ("agent_run", "code"),
        ("human_review", "code"),
        ("agent_run", "commit"),
        ("agent_run", "check_pull_request"),
        ("pull_request_check", "pull_request_check"),
    ]


def test_a_delivery_without_pull_request_does_not_complete_the_development():
    developer = FakeDeveloper(commit=AgentResult(False, "git push: Authentication failed"))

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert result["outcome"] == COMMIT_FAILED
    assert "not delivered in a pull request" in result["summary"] and "Authentication failed" in result["summary"]
    assert result["pull_request"] is None
    assert result["records"][-1]["success"] is False


def test_the_pull_request_is_kept_and_shown_first_in_the_summary():
    result, _ = run_with_replies(build(FakeDeveloper()), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED and result["pull_request"] == PULL_REQUEST
    assert result["summary"].startswith(f"The pull request was approved and merged: {PULL_REQUEST}. The task is done.\n\n")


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
        ("check_pull_request", []),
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
    assert result["records"][-1] == {**result["records"][-1], "kind": "pull_request_check", "verdict": "approved"}


def test_a_pending_review_waits_again_and_says_what_is_missing():
    pending = AgentResult(True, "Nobody reviewed it yet.", session="s", verdict=V.PENDING)
    developer = FakeDeveloper(check=[pending, V.APPROVED])

    result, shown = run_with_replies(build(developer), initial_development_state("SCRUM-1"), [*APPROVED_AND_REVIEWED, "reviewed"])

    assert "not ready yet" in shown[3] and "Nobody reviewed it yet." in shown[3]
    assert result["outcome"] == COMPLETED


def test_a_check_that_failed_waits_again():
    developer = FakeDeveloper(check=[AgentResult(False, "OpenCode timed out."), V.APPROVED])

    result, shown = run_with_replies(build(developer), initial_development_state("SCRUM-1"), [*APPROVED_AND_REVIEWED, "reviewed"])

    assert "OpenCode timed out." in shown[3] and result["outcome"] == COMPLETED


def test_requested_changes_go_back_to_the_coder_and_the_same_pull_request_waits_again():
    changes = AgentResult(True, "Rename foo to bar.", session="s", verdict=V.CHANGES_REQUESTED)
    developer = FakeDeveloper(check=[changes, V.APPROVED])
    replies = ["yes", "yes", "reviewed", "yes", "reviewed"]

    result, shown = run_with_replies(build(developer), initial_development_state("SCRUM-1"), replies)

    assert [call[0] for call in developer.calls] == [
        "plan", "code", "commit", "check_pull_request", "code", "commit", "check_pull_request"]
    assert developer.calls[4] == ("code", "SCRUM-1", "Rename foo to bar.")
    assert "pushed to the same pull request" in shown[4] and result["outcome"] == COMPLETED


def test_a_pull_request_round_starts_the_code_reviews_again():
    developer = FakeDeveloper(check=[V.CHANGES_REQUESTED, V.APPROVED])
    replies = ["yes", "change x", "yes", "reviewed", "change y", "yes", "reviewed"]

    result, _ = run_with_replies(build(developer, max_iterations=2), initial_development_state("SCRUM-1"), replies)

    assert result["outcome"] == COMPLETED


def test_a_pull_request_merged_without_approval_completes_the_task_and_says_so():
    developer = FakeDeveloper(check=V.MERGED_WITHOUT_APPROVAL)

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == COMPLETED and "merged without an approval" in result["summary"]
    assert result["records"][-1]["verdict"] == "merged_without_approval"


def test_a_development_started_before_the_pull_request_review_still_waits_for_it():
    old_state = {key: value for key, value in initial_development_state("SCRUM-1").items()
                 if key not in ("pull_request", "pull_request_verdict", "pull_request_check")}

    result, shown = run_with_replies(build(FakeDeveloper()), old_state, APPROVED_AND_REVIEWED)

    assert PULL_REQUEST in shown[2] and result["outcome"] == COMPLETED


def test_a_closed_pull_request_ends_the_development():
    result, _ = run_with_replies(build(FakeDeveloper(check=V.CLOSED)), initial_development_state("SCRUM-1"), APPROVED_AND_REVIEWED)

    assert result["outcome"] == PULL_REQUEST_CLOSED
    assert result["summary"].startswith(f"The pull request was closed without merging: {PULL_REQUEST}.")
