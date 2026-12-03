from datetime import date, timedelta

from agent_flow.domain.metrics import (
    DevelopmentMetrics,
    StoryEstimate,
    StoryTaskReviews,
    backlog_metrics,
    development_metrics,
    development_summary,
    planning_metrics,
    sprint_burndown_metrics,
)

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


def story_review(story, status):
    return {
        "kind": "human_review",
        "at": "2026-12-01T10:05:00+00:00",
        "stage": "story",
        "approved": status == "approved",
        "feedback": "shorter" if status is None else "",
        "story": story,
        "status": status,
    }


def answer(unknown=False):
    return {
        "kind": "human_answer",
        "at": "2026-12-01T10:01:00+00:00",
        "story": None,
        "questions": ["Who books the rooms?"],
        "answer": "No sé" if unknown else "Teachers",
        "unknown": unknown,
    }


def goal_proposal(round):
    return {
        "kind": "agent_proposal",
        "at": "2026-12-01T10:02:00+00:00",
        "agent": "product_owner",
        "step": "product_goal",
        "round": round,
        "story": None,
        "proposal": {"product_goal": f"Goal {round}"},
        "problems": [],
    }


def tagged(flow, run_id, records):
    return [{**record, "workflow": flow, "run": run_id} for record in records]


def test_metrics_of_the_project_start():
    records = tagged("generate", "r1", [
        run("analyze_context", 2.0, USAGE),
        answer(),
        answer(unknown=True),
        run("propose_product_goal", 1.0, USAGE),
        goal_proposal(1),
        review("product_goal", False),
        run("propose_product_goal", 1.0, USAGE),
        goal_proposal(2),
        review("product_goal", True),
        run("generate_stories", 3.0, USAGE),
        story_review("US-1", None),
        run("refine_story", 1.0, USAGE),
        story_review("US-1", "approved"),
        story_review("US-2", "rejected"),
        story_review("US-3", "approved"),
        run("publish_stories", 0.5, USAGE),
    ])

    metrics = backlog_metrics(records).generate

    assert metrics.runs == 1
    assert metrics.total_tokens == 118 * 6
    assert metrics.duration_s == 8.5
    assert metrics.human_clarifications == 2
    assert (metrics.product_goal_iterations, metrics.product_goal_approved) == (2, True)
    assert (metrics.stories_reviewed, metrics.story_acceptance_rate) == (3, 0.667)
    assert (metrics.story_rejection_rate, metrics.story_limit_rate) == (0.333, 0.0)


def test_a_product_goal_the_human_wrote_after_the_last_proposal_is_not_approved():
    records = [record for round in range(1, 7) for record in (goal_proposal(round), review("product_goal", False))]

    metrics = backlog_metrics(tagged("generate", "r1", records)).generate

    assert (metrics.product_goal_iterations, metrics.product_goal_approved) == (6, False)


def test_the_stories_added_outside_the_project_start_count_apart():
    records = [
        *tagged("generate", "r1", [run("generate_stories", 1.0, USAGE), story_review("US-1", "approved")]),
        *tagged("add", "r2", [run("add_story", 2.0, USAGE), answer(), story_review("US-2", "approved")]),
        *tagged("add", "r3", [
            run("add_story", 2.0, USAGE),
            story_review("US-3", None),
            run("refine_story", 1.0, USAGE),
            story_review("US-3", "needs_human_validation"),
        ]),
    ]

    metrics = backlog_metrics(records)

    assert (metrics.add.runs, metrics.add.duration_s, metrics.add.human_clarifications) == (2, 5.0, 1)
    assert (metrics.add.stories_reviewed, metrics.add.story_acceptance_rate) == (2, 0.5)
    assert (metrics.add.story_rejection_rate, metrics.add.story_limit_rate) == (0.0, 0.5)
    assert (metrics.generate.stories_reviewed, metrics.generate.story_acceptance_rate) == (1, 1.0)


def test_refined_versions_and_refinements_until_approval():
    approved_second = tagged("refine", "r1", [
        story_review("US-1", None),
        run("refine_story", 1.0, USAGE),
        story_review("US-1", None),
        run("refine_story", 1.0, USAGE),
        story_review("US-1", "approved"),
        run("publish_stories", 0.5, USAGE),
    ])
    rejected = tagged("refine", "r2", [
        story_review("US-2", None),
        run("refine_story", 1.0, USAGE),
        story_review("US-2", "rejected"),
    ])
    approved_first = tagged("refine", "r3", [
        story_review("US-1", None),
        run("refine_story", 1.0, USAGE),
        story_review("US-1", "approved"),
    ])

    metrics = backlog_metrics([*approved_second, *rejected, *approved_first]).refine

    assert metrics.runs == 3
    assert metrics.refined_versions == 4
    assert metrics.refinement_acceptance_rate == 0.5
    assert metrics.average_refinements_to_approve == 1.5


def test_the_refinements_of_a_story_add_up_across_flows():
    records = [
        *tagged("generate", "r1", [
            story_review("US-1", None),
            run("refine_story", 1.0, USAGE),
            story_review("US-1", "approved"),
            story_review("US-2", "rejected"),
        ]),
        *tagged("refine", "r2", [
            story_review("US-1", None),
            run("refine_story", 1.0, USAGE),
            story_review("US-1", None),
            run("refine_story", 1.0, USAGE),
            story_review("US-1", "approved"),
        ]),
        *tagged("add", "r3", [run("add_story", 1.0, USAGE), story_review("US-3", "approved")]),
        *tagged("refine", "r4", [
            story_review("US-1", None),
            run("refine_story", 1.0, USAGE),
            story_review("US-1", "rejected"),
        ]),
    ]

    stories = backlog_metrics(records).stories

    assert [(s.story, s.refinements) for s in stories] == [("US-1", 4), ("US-2", 0), ("US-3", 0)]


def test_a_flow_without_finished_runs_has_no_rates():
    metrics = backlog_metrics([])

    assert (metrics.generate.runs, metrics.generate.total_tokens, metrics.generate.story_acceptance_rate) == (0, 0, None)
    assert (metrics.add.story_rejection_rate, metrics.add.story_limit_rate) == (None, None)
    assert (metrics.generate.product_goal_iterations, metrics.generate.product_goal_approved) == (None, None)
    assert (metrics.refine.refinement_acceptance_rate, metrics.refine.average_refinements_to_approve) == (None, None)


def agent_run(agent, action, duration_s, questions=()):
    return {**run(action, duration_s, USAGE, questions), "agent": agent}


def proposal(agent, step, round, proposal, story=None, problems=()):
    return {
        "kind": "agent_proposal",
        "at": "2026-12-02T10:00:00+00:00",
        "agent": agent,
        "step": step,
        "round": round,
        "story": story,
        "proposal": proposal,
        "problems": list(problems),
    }


def selection(round, points, selected, problems=()):
    return proposal("developer", "selection", round, {"story_points": points, "selected": selected}, problems=problems)


def tasks(round, story, hours=(), problems=()):
    drafts = [{"summary": "A task", "description": "", "acceptance_criteria": [], "hours": value} for value in hours]
    return proposal("developer", "tasks", round, {"tasks": drafts}, story=story, problems=problems)


def test_metrics_of_a_sprint_planning():
    records = [
        agent_run("product_owner", "propose_goal", 2.0),
        proposal("product_owner", "goal", 1, {"goal": "Log in"}),
        review("goal", False),
        agent_run("product_owner", "propose_goal", 2.0),
        proposal("product_owner", "goal", 2, {"goal": "Log in safely"}),
        review("goal", True),
        agent_run("product_owner", "propose_candidates", 1.0),
        proposal("product_owner", "candidates", 1, {"candidates": ["S-1", "S-2"]}),
        review("candidates", True),
        agent_run("developer", "estimate", 4.0, questions=["Is S-2 blocked?"]),
        selection(1, {"S-1": 0, "S-2": 3, "S-3": 8}, ["S-1", "S-2"], problems=["Give positive story points."]),
        agent_run("developer", "estimate", 4.0),
        answer(),
        agent_run("developer", "estimate", 4.0),
        selection(2, {"S-1": 3, "S-2": 5, "S-3": 8}, ["S-1", "S-2"]),
        review("selection", False),
        agent_run("developer", "estimate", 4.0),
        selection(3, {"S-1": 5, "S-2": 5, "S-3": 3}, ["S-1", "S-2"]),
        review("selection", True),
        agent_run("developer", "break_down", 3.0, questions=["Which database?"]),
        tasks(1, "S-1", [4, 3]),
        review("tasks", False),
        agent_run("developer", "break_down", 3.0),
        tasks(2, "S-1", [4, 5]),
        review("tasks", True),
        agent_run("developer", "break_down", 3.0),
        tasks(1, "S-2", [10], problems=["Each task takes at most 8 hours."]),
        tasks(2, "S-2", [2.5]),
        review("tasks", True),
        agent_run("developer", "publish", 6.0, questions=["Which board?"]),
        proposal("developer", "publish", 1, {"sprint_id": "42"}),
    ]

    metrics = planning_metrics(records)

    assert metrics.product_owner.tokens == {key: value * 3 for key, value in USAGE.items()}
    assert metrics.product_owner.duration_s == 5.0
    assert metrics.developer.total_tokens == 118 * 8
    assert metrics.developer.duration_s == 31.0
    assert metrics.human_clarifications == 2
    assert (metrics.sprint_goal_iterations, metrics.sprint_goal_approved) == (2, True)
    assert (metrics.candidates_iterations, metrics.candidates_approved) == (1, True)
    assert (metrics.selection_iterations, metrics.selection_approved) == (3, True)
    assert (metrics.task_proposals_reviewed, metrics.task_acceptance_rate) == (3, 0.667)
    assert metrics.tasks_per_story == [StoryTaskReviews("S-1", 2, 1), StoryTaskReviews("S-2", 1, 1)]
    assert [story.acceptance_rate for story in metrics.tasks_per_story] == [0.5, 1.0]
    assert metrics.estimates == [StoryEstimate("S-1", 3, 5), StoryEstimate("S-2", 5, 5)]
    assert [estimate.deviation for estimate in metrics.estimates] == [2, 0]
    assert metrics.estimation_deviation == 1.0
    assert metrics.task_hours == [StoryEstimate("S-1", 7, 9), StoryEstimate("S-2", 2.5, 2.5)]
    assert metrics.task_hours_deviation == 1.0


def test_a_planning_that_did_not_approve_the_selection_has_no_estimates():
    records = [
        proposal("product_owner", "goal", 1, {"goal": "Log in"}),
        review("goal", True),
        selection(1, {"S-1": 3}, ["S-1"]),
        review("selection", False),
    ]

    metrics = planning_metrics(records)

    assert metrics.estimates == []
    assert metrics.estimation_deviation is None
    assert (metrics.selection_iterations, metrics.selection_approved) == (1, False)
    assert (metrics.candidates_iterations, metrics.candidates_approved) == (None, None)
    assert (metrics.task_proposals_reviewed, metrics.task_acceptance_rate) == (0, None)


def test_proposals_that_never_reached_the_human_are_not_approved():
    records = [
        proposal("product_owner", "goal", 1, {"goal": ""}, problems=["Write a goal."]),
        proposal("product_owner", "goal", 2, {"goal": ""}, problems=["Write a goal."]),
        tasks(1, "S-1", problems=["Each task takes at most 8 hours."]),
    ]

    metrics = planning_metrics(records)

    assert (metrics.sprint_goal_iterations, metrics.sprint_goal_approved) == (2, False)
    assert metrics.tasks_per_story == [StoryTaskReviews("S-1", 0, 0)]
    assert metrics.tasks_per_story[0].acceptance_rate is None


def test_the_deviation_of_points_with_decimals_is_rounded():
    assert StoryEstimate("S-1", 1.3, 2.1).deviation == 0.8


def test_a_planning_without_records_has_no_values():
    metrics = planning_metrics([])

    assert (metrics.sprint_goal_iterations, metrics.sprint_goal_approved) == (None, None)
    assert metrics.product_owner.total_tokens == metrics.developer.total_tokens == 0


def publish(stories, problems=()):
    return proposal("developer", "publish", 1, {"sprint_id": "42", "stories": stories}, problems=problems)


def code_approved(at):
    return {**review("code", True), "at": at}


SPRINT_PLANNING = [
    tasks(1, "S-1", [4, 3]),
    review("tasks", False),
    tasks(2, "S-1", [4, 5]),
    review("tasks", True),
    tasks(1, "S-2", [2.5]),
    review("tasks", True),
    publish({"S-1": ["T-1"]}, problems=["Write the keys of every story."]),
    publish({"S-1": ["T-1", "T-2"], "S-2": ["T-3"]}),
]


def test_the_burndown_burns_the_hours_of_each_task_on_the_day_its_code_was_approved():
    developments = {
        "T-1": [review("plan", True), review("code", False), code_approved("2026-12-03T15:00:00+00:00")],
        "T-3": [code_approved("2026-12-10T15:00:00+00:00")],
    }

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 5))

    assert (metrics.total_hours, metrics.tasks, metrics.completed_tasks, metrics.completion_rate) == (11.5, 3, 1, 0.333)
    assert [day.day for day in metrics.burndown] == [date(2026, 12, 2) + timedelta(days=offset) for offset in range(8)]
    assert [day.ideal for day in metrics.burndown] == [11.5, 9.857, 8.214, 6.571, 4.929, 3.286, 1.643, 0.0]
    assert [day.remaining for day in metrics.burndown] == [11.5, 7.5, 7.5, 7.5, None, None, None, None]


def test_a_story_whose_keys_do_not_match_its_tasks_splits_its_hours_evenly():
    planning = [tasks(1, "S-1", [4, 5]), review("tasks", True), publish({"S-1": ["T-1", "T-2", "T-3"]})]

    metrics = sprint_burndown_metrics(planning, {}, date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 3))

    assert metrics.total_hours == 9.0
    assert [day.remaining for day in metrics.burndown] == [9.0, 9.0]


def test_only_the_sprint_tasks_with_a_dated_approval_count_as_completed():
    developments = {"T-2": [], "T-9": [code_approved("2026-12-03T15:00:00+00:00")]}

    metrics = sprint_burndown_metrics(SPRINT_PLANNING, developments, date(2026, 12, 2), date(2026, 12, 4), date(2026, 12, 4))

    assert (metrics.completed_tasks, metrics.completion_rate) == (0, 0.0)
    assert [day.remaining for day in metrics.burndown] == [11.5, 11.5, 11.5]


def test_a_sprint_without_a_publication_has_no_tasks():
    metrics = sprint_burndown_metrics([], {}, date(2026, 12, 2), date(2026, 12, 4), date(2026, 12, 2))

    assert (metrics.total_hours, metrics.tasks, metrics.completion_rate) == (0, 0, None)
    assert [(day.ideal, day.remaining) for day in metrics.burndown] == [(0, 0), (0, None), (0, None)]
