from agent_flow.domain.metrics.backlog import backlog_metrics
from tests.unit.domain.metrics.records import USAGE, answer, review, run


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
