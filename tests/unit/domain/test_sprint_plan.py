from agent_flow.domain.sprint_plan import (
    candidate_problems,
    format_backlog_item,
    format_points,
    goal_problems,
    selected_points,
    selection_problems,
    task_description,
    task_problems,
)

BACKLOG = [
    {"key": "SCRUM-1", "summary": "Log in", "description": "As a user I want to log in.", "story_points": None},
    {"key": "SCRUM-2", "summary": "Log out", "description": "", "story_points": 2.0},
]


def task(summary="Create the login form", hours=4, criteria=("The form has email and password fields",)):
    return {"summary": summary, "description": "Build it.", "acceptance_criteria": list(criteria), "hours": hours}


def test_the_goal_needs_text():
    assert goal_problems("Users can log in.") == []
    assert goal_problems(" ") == ["The sprint goal is empty."]


def test_the_candidates_come_from_the_backlog():
    assert candidate_problems(["SCRUM-1"], BACKLOG) == []
    assert candidate_problems([], BACKLOG) == ["Choose at least one candidate story."]
    assert candidate_problems(["SCRUM-9"], BACKLOG) == ["These stories are not in the backlog: SCRUM-9."]


def test_a_selection_within_the_capacity_has_no_problems():
    selection = {"story_points": {"SCRUM-1": 5, "SCRUM-2": 2}, "selected": ["SCRUM-1", "SCRUM-2"]}

    assert selection_problems(selection, ["SCRUM-1", "SCRUM-2"], capacity=7) == []
    assert selected_points(selection) == 7


def test_the_selected_points_cannot_pass_the_capacity():
    selection = {"story_points": {"SCRUM-1": 5, "SCRUM-2": 3}, "selected": ["SCRUM-1", "SCRUM-2"]}

    assert selection_problems(selection, ["SCRUM-1", "SCRUM-2"], capacity=7) == [
        "The selected stories add up to 8 points, more than the capacity of 7. Select fewer stories."
    ]


def test_every_candidate_needs_positive_points_and_only_candidates_can_be_selected():
    selection = {"story_points": {"SCRUM-1": 0}, "selected": ["SCRUM-3"]}

    assert selection_problems(selection, ["SCRUM-1", "SCRUM-2"], capacity=20) == [
        "Only candidate stories can be selected, not SCRUM-3.",
        "Give story points to every candidate story. Missing: SCRUM-2.",
        "Story points must be more than 0: SCRUM-1.",
    ]


def test_each_story_is_selected_only_once():
    selection = {"story_points": {"SCRUM-1": 5}, "selected": ["SCRUM-1", "SCRUM-1"]}

    assert selection_problems(selection, ["SCRUM-1"], capacity=8) == ["Select each story only once: SCRUM-1."]
    assert selected_points(selection) == 5


def test_at_least_one_story_must_be_selected():
    assert selection_problems({"story_points": {"SCRUM-1": 3}, "selected": []}, ["SCRUM-1"], 20) == [
        "Select at least one story."
    ]


def test_tasks_of_a_working_day_or_less_with_criteria_have_no_problems():
    assert task_problems([task(hours=8), task(hours=0.5)]) == []


def test_a_task_takes_more_than_0_and_at_most_8_hours():
    assert task_problems([task(hours=12), task(hours=0)]) == [
        "Task 1 takes 12 hours. Each task must take more than 0 and at most 8 hours: split bigger tasks.",
        "Task 2 takes 0 hours. Each task must take more than 0 and at most 8 hours: split bigger tasks.",
    ]


def test_a_task_needs_a_summary_and_acceptance_criteria():
    assert task_problems([task(summary=" ", criteria=[" "])]) == [
        "Task 1 has no summary.",
        "Task 1 has no acceptance criteria.",
    ]


def test_a_story_needs_at_least_one_task():
    assert task_problems([]) == ["Break the story into at least one task."]


def test_points_are_shown_without_needless_decimals():
    assert (format_points(5.0), format_points(0.5)) == ("5", "0.5")


def test_backlog_items_as_text():
    assert format_backlog_item(BACKLOG[0]) == "[SCRUM-1] Log in\nStory points: not estimated\n\nAs a user I want to log in."
    assert format_backlog_item(BACKLOG[1]) == "[SCRUM-2] Log out\nStory points: 2"


def test_the_task_description_includes_its_acceptance_criteria():
    assert task_description(task()) == "Build it.\n\nAcceptance criteria:\n1. The form has email and password fields"
