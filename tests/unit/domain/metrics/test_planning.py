from agent_flow.domain.metrics.planning import StoryEstimate, StoryTaskReviews, planning_metrics
from tests.unit.domain.metrics.records import USAGE, agent_run, answer, proposal, review, tasks


def selection(round, points, selected, problems=()):
    return proposal("developer", "selection", round, {"story_points": points, "selected": selected}, problems=problems)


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
