from agent_flow.domain.agent_run import AgentResult
from agent_flow.infrastructure.orchestration.langgraph.records import run_agent


def test_an_agent_that_paused_to_ask_gives_its_own_start_and_time():
    paused = AgentResult(success=True, output=None, started_at="2026-11-30T12:00:00+00:00", duration_s=4.5)

    _, record = run_agent("product_owner", "analyze_context", lambda: paused)

    assert (record["at"], record["duration_s"]) == ("2026-11-30T12:00:00+00:00", 4.5)


def test_otherwise_the_run_is_timed_around_the_call():
    _, record = run_agent("developer", "plan", lambda: AgentResult(success=True, output="The plan."))

    assert record["at"] is not None
    assert record["duration_s"] >= 0
