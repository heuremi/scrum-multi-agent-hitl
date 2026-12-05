from unittest.mock import ANY

from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMMIT_FAILED, COMPLETED, PLAN_LIMIT_REACHED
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


def build(developer, max_iterations=3, max_questions=4):
    classifier = FakeChatModel(default="CHANGES")
    return build_development_graph(
        developer, classifier, max_iterations, checkpointer=InMemorySaver(), max_questions=max_questions
    )


def test_approved_plan_and_code_are_committed_and_recorded():
    developer = FakeDeveloper()

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert result["outcome"] == COMPLETED
    assert [call[0] for call in developer.calls] == ["plan", "code", "commit"]
    steps = [(record["kind"], record.get("action") or record.get("stage")) for record in result["records"]]
    assert steps == [
        ("agent_run", "plan"),
        ("human_review", "plan"),
        ("agent_run", "code"),
        ("human_review", "code"),
        ("agent_run", "commit"),
    ]


def test_a_delivery_without_pull_request_does_not_complete_the_development():
    developer = FakeDeveloper(commit=AgentResult(False, "git push: Authentication failed"))

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert result["outcome"] == COMMIT_FAILED
    assert "not delivered in a pull request" in result["summary"] and "Authentication failed" in result["summary"]
    assert result["pull_request"] is None
    assert result["records"][-1]["success"] is False


def test_the_pull_request_is_kept_and_shown_first_in_the_summary():
    result, _ = run_with_replies(build(FakeDeveloper()), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert result["outcome"] == COMPLETED and result["pull_request"] == PULL_REQUEST
    assert result["summary"].startswith(f"The plan and the code were approved. Pull request: {PULL_REQUEST}\n\n")


def test_plan_feedback_goes_back_to_the_developer():
    developer = FakeDeveloper()

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["add tests", "yes", "yes"])

    assert developer.calls[1] == ("plan", "SCRUM-1", "add tests")
    assert result["outcome"] == COMPLETED


def test_plan_limit_reached():
    replies = ["change it", "change it again"]

    result, _ = run_with_replies(build(FakeDeveloper(), max_iterations=2), initial_development_state("SCRUM-1"), replies)

    assert result["outcome"] == PLAN_LIMIT_REACHED
    assert "not approved after 2 tries" in result["summary"]


def test_the_developer_questions_are_recorded_with_its_run():
    plan = AgentResult(success=True, output="The plan.", questions=["Which database?", "Is login required?"])

    result, _ = run_with_replies(build(FakeDeveloper(plan=plan)), initial_development_state("SCRUM-1"), ["yes", "yes"])

    runs = [record for record in result["records"] if record["kind"] == "agent_run"]
    assert [(record["action"], record["questions"]) for record in runs] == [
        ("plan", ["Which database?", "Is login required?"]),
        ("code", []),
        ("commit", []),
    ]


def test_the_developer_asks_waits_and_goes_on_with_the_answers_in_the_same_attempt():
    developer = FakeDeveloper(plan=[ASKS, "The plan."])

    result, shown = run_with_replies(build(developer), initial_development_state("SCRUM-1"), [[PYTHON], "yes", "yes"])

    assert shown[0] == {"questions": [LANGUAGE]}
    assert developer.continued[1] == (
        "plan", "s", [{"question": "Which language?", "answer": "Python", "unknown": False, "at": ANY}], 3
    )
    assert result["plan_iterations"] == 1 and result["outcome"] == COMPLETED
    kinds = [(r["kind"], r.get("action") or r.get("stage")) for r in result["records"]][:4]
    assert kinds == [("agent_run", "plan"), ("human_answer", None), ("agent_run", "plan"), ("human_review", "plan")]


def test_the_coder_can_ask_too():
    developer = FakeDeveloper(code=[ASKS, "The code."])

    result, _ = run_with_replies(build(developer), initial_development_state("SCRUM-1"), ["yes", [PYTHON], "yes"])

    assert result["code_iterations"] == 1 and result["outcome"] == COMPLETED


def test_after_the_last_question_the_step_goes_on_without_questions_left():
    developer = FakeDeveloper(plan=[ASKS, "The plan."])

    run_with_replies(build(developer, max_questions=1), initial_development_state("SCRUM-1"), [[PYTHON], "yes", "yes"])

    assert [left for *_, left in developer.continued[:2]] == [1, 0]


def test_a_failed_continuation_goes_to_the_review_and_the_next_attempt_starts_clean():
    failed = AgentResult(False, "OpenCode failed.", session="s")
    developer = FakeDeveloper(plan=[ASKS, failed, "The plan."])

    result, shown = run_with_replies(
        build(developer), initial_development_state("SCRUM-1"), [[PYTHON], "try again", "yes", "yes"]
    )

    assert "OpenCode failed." in shown[1]
    assert developer.continued[2] == ("plan", "s", [], 4)  # a new attempt: no answers, all the questions again


def test_without_questions_allowed_the_developer_gets_none():
    developer = FakeDeveloper()

    run_with_replies(build(developer, max_questions=0), initial_development_state("SCRUM-1"), ["yes", "yes"])

    assert {left for *_, left in developer.continued} == {0}
