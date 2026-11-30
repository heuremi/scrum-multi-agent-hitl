from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMPLETED, PLAN_LIMIT_REACHED
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import (
    build_development_graph,
    initial_development_state,
)
from tests.fakes import FakeChatModel, FakeDeveloper
from tests.helpers import run_with_replies


def build(developer, max_iterations=3):
    classifier = FakeChatModel(default="CHANGES")
    return build_development_graph(developer, classifier, max_iterations, checkpointer=InMemorySaver())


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
