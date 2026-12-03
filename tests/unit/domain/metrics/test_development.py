from agent_flow.domain.metrics.development import TaskMetrics, task_metrics, task_summary
from tests.unit.domain.metrics.records import USAGE, review, run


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

    metrics = task_metrics([records])

    assert metrics.developments == 1
    assert metrics.tokens == {key: value * 6 for key, value in USAGE.items()}
    assert metrics.total_tokens == 118 * 6
    assert metrics.duration_s == 21.75
    assert metrics.human_clarifications == 2
    assert metrics.human_revision_cost == 1
    assert metrics.plan_approved is True
    assert metrics.code_approved is True


def test_a_task_developed_again_sums_every_development():
    plan_limit = [
        run("plan", 2.0, USAGE, questions=["Which database?"]),
        review("plan", False),
        run("plan", 2.0, USAGE),
        review("plan", False),
    ]
    completed = [
        run("plan", 3.0, USAGE),
        review("plan", True),
        {**run("code", 5.0, USAGE), "changes": {"written_lines": 10, "reworked_lines": 2, "files_changed_by_commands": 1}},
        review("code", False),
        {**run("code", 4.0, USAGE), "changes": {"written_lines": 6, "reworked_lines": 0, "files_changed_by_commands": 0}},
        review("code", True),
    ]

    metrics = task_metrics([plan_limit, completed])

    assert metrics.developments == 2
    assert metrics.total_tokens == 118 * 5
    assert metrics.duration_s == 16.0
    assert metrics.human_clarifications == 1
    assert metrics.human_revision_cost == 1
    assert (metrics.plan_approved, metrics.code_approved) == (True, True)
    assert metrics.rework_ratio == round(2 / 16, 3)
    assert metrics.files_changed_by_commands == 1


def test_older_records_without_tokens_or_questions_count_as_zero():
    older_run = {key: value for key, value in run("plan", 2.0).items() if key != "questions"}

    metrics = task_metrics([[older_run, review("plan", False)]])

    assert metrics.total_tokens == 0
    assert metrics.plan_approved is False
    assert metrics.code_approved is None


def test_the_rates_count_only_the_tasks_that_reached_each_review():
    tasks = [
        metrics(plan_approved=False, code_approved=None),
        metrics(plan_approved=True, code_approved=False, developments=2),
        metrics(plan_approved=True, code_approved=True),
        metrics(plan_approved=None, code_approved=None),
    ]

    summary = task_summary(tasks)

    assert (summary.tasks, summary.developments) == (4, 5)
    assert summary.plans_reviewed == 3
    assert summary.unapproved_plan_rate == 0.333
    assert summary.code_reviewed == 2
    assert summary.code_acceptance_rate == 0.5


def test_the_summary_adds_up_the_cost_and_the_clarifications_of_every_task():
    summary = task_summary([metrics(tokens=USAGE, duration_s=2.5, human_clarifications=1), metrics(tokens=USAGE, duration_s=3.0)])

    assert summary.tokens == {key: value * 2 for key, value in USAGE.items()}
    assert summary.total_tokens == 118 * 2
    assert summary.duration_s == 5.5
    assert summary.human_clarifications == 1


def test_no_rate_without_reviews():
    summary = task_summary([])

    assert summary.unapproved_plan_rate is None
    assert summary.code_acceptance_rate is None
    assert summary.total_tokens == 0


def test_rework_ratio_is_the_share_of_the_written_lines_that_were_reworked():
    records = [
        {**run("code", 5.0), "changes": {"written_lines": 10, "reworked_lines": 2, "files_changed_by_commands": 0}},
        review("code", False),
        {**run("code", 5.0), "changes": {"written_lines": 4, "reworked_lines": 0, "files_changed_by_commands": 1}},
        review("code", True),
        {**run("commit", 1.0), "changes": None},
    ]

    metrics = task_metrics([records])

    assert metrics.rework_ratio == round(2 / 14, 3)
    assert metrics.files_changed_by_commands == 1


def test_no_rework_ratio_without_written_lines():
    assert task_metrics([[run("plan", 2.0)]]).rework_ratio is None


def metrics(plan_approved=None, code_approved=None, developments=1, tokens=None, duration_s=0, human_clarifications=0):
    return TaskMetrics(
        developments=developments,
        tokens=tokens or {},
        duration_s=duration_s,
        human_clarifications=human_clarifications,
        human_revision_cost=0,
        plan_approved=plan_approved,
        code_approved=code_approved,
        rework_ratio=None,
        files_changed_by_commands=0,
    )
