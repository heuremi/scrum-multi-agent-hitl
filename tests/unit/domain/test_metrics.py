from agent_flow.domain.metrics import DevelopmentMetrics, development_metrics, development_summary

USAGE = {"input_tokens": 10, "output_tokens": 5, "reasoning_tokens": 2, "cache_read_tokens": 100, "cache_write_tokens": 1}


def run(action, duration_s, usage=None, questions=()):
    return {
        "kind": "agent_run",
        "at": "2026-11-29T10:00:00+00:00",
        "agent": "developer",
        "action": action,
        "model": "fake-model",
        "duration_s": duration_s,
        "success": True,
        "usage": usage,
        "questions": list(questions),
    }


def review(stage, approved):
    return {
        "kind": "human_review",
        "at": "2026-11-29T10:05:00+00:00",
        "stage": stage,
        "approved": approved,
        "feedback": "" if approved else "change it",
    }


def test_metrics_of_a_development_that_needed_corrections():
    records = [
        run("prepare_repo", 1.5, USAGE),
        run("plan", 2.0, USAGE, questions=["Which database?", "Is login required?"]),
        review("plan", False),
        run("plan", 2.0, USAGE),
        review("plan", True),
        run("code", 10.0, USAGE),
        review("code", False),
        run("code", 5.25, USAGE),
        review("code", True),
        run("commit", 1.0, USAGE),
    ]

    metrics = development_metrics(records)

    assert metrics.tokens == {key: value * 6 for key, value in USAGE.items()}
    assert metrics.total_tokens == 118 * 6
    assert metrics.duration_s == 21.75
    assert metrics.human_clarifications == 2
    assert metrics.human_revision_cost == 1
    assert metrics.plan_approved is True
    assert metrics.code_approved is True


def test_older_records_without_tokens_or_questions_count_as_zero():
    older_run = {key: value for key, value in run("plan", 2.0).items() if key != "questions"}

    metrics = development_metrics([older_run, review("plan", False)])

    assert metrics.total_tokens == 0
    assert metrics.plan_approved is False
    assert metrics.code_approved is None


def test_the_rates_count_only_the_developments_that_reached_each_review():
    developments = [
        metrics(plan_approved=False, code_approved=None),
        metrics(plan_approved=True, code_approved=False),
        metrics(plan_approved=True, code_approved=True),
        metrics(plan_approved=None, code_approved=None),
    ]

    summary = development_summary(developments)

    assert summary.developments == 4
    assert summary.plans_reviewed == 3
    assert summary.unapproved_plan_rate == 0.333
    assert summary.code_reviewed == 2
    assert summary.code_acceptance_rate == 0.5


def test_no_rate_without_reviews():
    summary = development_summary([])

    assert summary.unapproved_plan_rate is None
    assert summary.code_acceptance_rate is None


def test_rework_ratio_is_the_share_of_the_written_lines_that_were_reworked():
    records = [
        {**run("code", 5.0), "changes": {"written_lines": 10, "reworked_lines": 2, "files_changed_by_commands": 0}},
        review("code", False),
        {**run("code", 5.0), "changes": {"written_lines": 4, "reworked_lines": 0, "files_changed_by_commands": 1}},
        review("code", True),
        {**run("commit", 1.0), "changes": None},
    ]

    metrics = development_metrics(records)

    assert metrics.rework_ratio == round(2 / 14, 3)
    assert metrics.files_changed_by_commands == 1


def test_no_rework_ratio_without_written_lines():
    assert development_metrics([run("plan", 2.0)]).rework_ratio is None


def metrics(plan_approved, code_approved):
    return DevelopmentMetrics(
        tokens={},
        duration_s=0,
        human_clarifications=0,
        human_revision_cost=0,
        plan_approved=plan_approved,
        code_approved=code_approved,
        rework_ratio=None,
        files_changed_by_commands=0,
    )
