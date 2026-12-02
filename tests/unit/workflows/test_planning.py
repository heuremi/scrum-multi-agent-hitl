import json
from datetime import date
from unittest.mock import ANY

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMPLETED, PLANNING_LIMIT_REACHED
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning import (
    build_planning_graph,
    initial_planning_state,
    sprint_plan,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.nodes import AgentFailed
from tests.fakes import FakeChatModel, FakeDeveloper, FakeProductOwner
from tests.helpers import run_with_replies

BACKLOG = [
    {"key": "SCRUM-1", "summary": "Log in", "description": "", "story_points": None},
    {"key": "SCRUM-2", "summary": "Log out", "description": "", "story_points": 2.0},
    {"key": "SCRUM-3", "summary": "Profile", "description": "", "story_points": None},
]
GOAL = "Users can log in and out."
CANDIDATES = ["SCRUM-1", "SCRUM-2"]
APPROVE_ALL = ["yes", "yes", "yes", "yes", "yes"]  # goal, candidates, selection and two stories
LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
ASKS = AgentResult(True, "", session="s", pending_questions=[LANGUAGE])


def selection(points, selected, notes=""):
    return notes + "\n```json\n" + json.dumps({"story_points": points, "selected": selected}) + "\n```"


SELECTION = selection({"SCRUM-1": 3, "SCRUM-2": 2}, ["SCRUM-1", "SCRUM-2"], notes="Log in needs a form and an API.")
OVER_CAPACITY = selection({"SCRUM-1": 8, "SCRUM-2": 2}, ["SCRUM-1", "SCRUM-2"])


def tasks(*summaries, hours=4):
    drafts = [{"summary": s, "description": "Do it.", "acceptance_criteria": ["It works."], "hours": hours} for s in summaries]
    return "```json\n" + json.dumps({"tasks": drafts}) + "\n```"


def product_owner(goals=(GOAL,), candidates=(CANDIDATES,)):
    return FakeProductOwner(goals=goals, candidates=candidates)


def run(product_owner, developer, replies, max_iterations=3, capacity=5, product_goal="", max_questions=0):
    classifier = FakeChatModel(default="CHANGES")
    graph = build_planning_graph(
        product_owner, developer, classifier, max_iterations, checkpointer=InMemorySaver(), max_questions=max_questions
    )
    state = initial_planning_state(BACKLOG, capacity, "Sprint 1", "2026-11-24", "2026-12-08", product_goal)
    return run_with_replies(graph, state, replies)


def steps(records):
    return [(record["kind"], record.get("step") or record.get("stage") or record.get("action")) for record in records]


def test_an_approved_planning_is_published_by_the_developer_without_another_review():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form", "API"), tasks("Button")])

    result, questions = run(product_owner(), developer, APPROVE_ALL)

    assert len(questions) == 5  # nobody reviews the publication
    assert result["outcome"] == COMPLETED
    assert result["summary"] == (
        "The sprint plan was approved and the Developer published it as sprint 42 (stories: 2, tasks: 3). "
        "Check it in the story tracker.\n\nNotes from the Developer:\nPublished."
    )
    assert result["publication"] == {"sprint_id": "42", "stories": {"SCRUM-1": ["TASK-1", "TASK-2"], "SCRUM-2": ["TASK-3"]}}
    assert developer.calls[-1][:4] == ("publish_sprint", "Sprint 1", date(2026, 11, 24), date(2026, 12, 8))
    assert developer.published_plan == sprint_plan(result)
    plan = sprint_plan(result)
    assert plan["goal"] == "Users can log in and out."
    assert [(story["key"], story["story_points"], [task["summary"] for task in story["tasks"]]) for story in plan["stories"]] == [
        ("SCRUM-1", 3.0, ["Form", "API"]),
        ("SCRUM-2", 2.0, ["Button"]),
    ]
    assert questions[0].startswith("The Product Owner proposes this sprint goal:\nUsers can log in and out.")
    assert "- SCRUM-1 Log in\n- SCRUM-2 Log out" in questions[1]
    assert "In the sprint (5 of 5 points):\n- SCRUM-1 Log in: 3 points (estimated now)\n- SCRUM-2 Log out: 2 points" in questions[2]
    assert "Stay in the backlog" not in questions[2]
    assert "Notes from the Developer:\nLog in needs a form and an API." in questions[2]
    assert "SCRUM-1 Log in (3 points, story 1 of 2)" in questions[3]
    assert "1. Form (4 h)" in questions[3]
    assert "Total: 8 hours." in questions[3]


def test_the_goal_is_approved_before_the_product_owner_chooses_the_stories():
    owner = product_owner()
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    run(owner, developer, APPROVE_ALL)

    assert owner.calls == [("propose_goal", 5, None, ""), ("propose_candidates", GOAL, None, "")]


def test_the_selection_shows_what_enters_the_sprint_and_what_stays_in_the_backlog():
    owner = product_owner(candidates=(["SCRUM-1", "SCRUM-2", "SCRUM-3"],))
    estimates = [selection({"SCRUM-1": 3, "SCRUM-2": 2, "SCRUM-3": 5}, ["SCRUM-1", "SCRUM-2"])]
    developer = FakeDeveloper(estimates=estimates, breakdowns=[tasks("Form"), tasks("Button")])

    _, questions = run(owner, developer, APPROVE_ALL)

    assert "Stay in the backlog:\n- SCRUM-3 Profile: 5 points (estimated now)" in questions[2]


def test_the_selection_shows_when_the_developer_changed_points_a_story_had():
    estimates = [selection({"SCRUM-1": 3, "SCRUM-2": 5}, ["SCRUM-1"])]
    developer = FakeDeveloper(estimates=estimates, breakdowns=[tasks("Form")])

    _, questions = run(product_owner(), developer, ["yes", "yes", "yes", "yes"])

    assert "- SCRUM-1 Log in: 3 points (estimated now)" in questions[2]
    assert "- SCRUM-2 Log out: 5 points (was 2)" in questions[2]


def test_every_proposal_and_review_is_recorded():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    result, _ = run(product_owner(), developer, APPROVE_ALL)

    assert steps(result["records"]) == [
        ("agent_run", "propose_goal"),
        ("agent_proposal", "goal"),
        ("human_review", "goal"),
        ("agent_run", "propose_candidates"),
        ("agent_proposal", "candidates"),
        ("human_review", "candidates"),
        ("agent_run", "estimate"),
        ("agent_proposal", "selection"),
        ("human_review", "selection"),
        ("agent_run", "break_down"),
        ("agent_proposal", "tasks"),
        ("human_review", "tasks"),
        ("agent_run", "break_down"),
        ("agent_proposal", "tasks"),
        ("human_review", "tasks"),
        ("agent_run", "publish"),
        ("agent_proposal", "publish"),
    ]
    records = result["records"]
    assert (records[0]["agent"], records[0]["model"], records[0]["success"]) == ("product_owner", "fake-model", True)
    assert records[1]["proposal"] == {"goal": GOAL}
    assert records[4]["proposal"] == {"candidates": CANDIDATES}
    assert records[7]["proposal"] == {"story_points": {"SCRUM-1": 3.0, "SCRUM-2": 2.0}, "selected": ["SCRUM-1", "SCRUM-2"]}
    assert records[10]["story"] == "SCRUM-1"


def test_the_developer_keeps_one_session_for_the_whole_planning():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    run(product_owner(), developer, APPROVE_ALL)

    assert [call[-1] for call in developer.calls] == [None, "developer-session", "developer-session", "developer-session"]


def test_the_product_owner_proposes_the_sprint_goal_toward_the_product_goal():
    owner = product_owner()
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form", "API"), tasks("Button")])

    run(owner, developer, APPROVE_ALL, product_goal="Teachers book rooms on their own.")

    assert owner.product_goal_seen == "Teachers book rooms on their own."


def test_feedback_on_the_goal_asks_the_product_owner_for_another_goal():
    owner = product_owner(goals=(GOAL, "Users can log in."), candidates=(["SCRUM-1"],))
    developer = FakeDeveloper(estimates=[selection({"SCRUM-1": 3}, ["SCRUM-1"])], breakdowns=[tasks("Form")])

    result, _ = run(owner, developer, ["Only log in", "yes", "yes", "yes", "yes"])

    assert owner.calls[1] == ("propose_goal", 5, GOAL, "The human reviewed your proposal and replied:\nOnly log in")
    assert owner.calls[2] == ("propose_candidates", "Users can log in.", None, "")
    assert result["outcome"] == COMPLETED


def test_the_product_owner_keeps_the_human_request_when_its_next_proposal_breaks_a_rule():
    owner = product_owner(candidates=(CANDIDATES, ["SCRUM-9"], ["SCRUM-1"]))
    developer = FakeDeveloper(estimates=[selection({"SCRUM-1": 3}, ["SCRUM-1"])], breakdowns=[tasks("Form")])

    run(owner, developer, ["yes", "Only log in", "yes", "yes", "yes"])

    feedback = owner.calls[3][3]
    assert "The human reviewed your proposal and replied:\nOnly log in" in feedback
    assert "These stories are not in the backlog: SCRUM-9." in feedback


def test_a_selection_over_the_capacity_goes_back_to_the_developer_before_the_human_sees_it():
    developer = FakeDeveloper(estimates=[OVER_CAPACITY, SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    result, questions = run(product_owner(), developer, APPROVE_ALL)

    assert developer.calls[1][4].startswith(
        "Your last answer breaks these rules. Fix them:\n- The selected stories add up to 10 points"
    )
    assert len(questions) == 5
    assert result["outcome"] == COMPLETED


def test_an_answer_without_json_goes_back_to_the_developer():
    developer = FakeDeveloper(estimates=["I think 3 points.", SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    run(product_owner(), developer, APPROVE_ALL)

    assert "no valid JSON block" in developer.calls[1][4]


def test_tasks_longer_than_a_working_day_go_back_to_the_developer():
    developer = FakeDeveloper(
        estimates=[SELECTION], breakdowns=[tasks("Everything", hours=12), tasks("Form"), tasks("Button")]
    )

    result, _ = run(product_owner(), developer, APPROVE_ALL)

    assert "Task 1 takes 12 hours" in developer.calls[2][3]
    assert [task["summary"] for task in result["approved_tasks"]["SCRUM-1"]] == ["Form"]


def test_the_planning_ends_when_a_step_reaches_the_limit():
    developer = FakeDeveloper(estimates=[OVER_CAPACITY, OVER_CAPACITY])

    result, _ = run(product_owner(), developer, ["yes", "yes"], max_iterations=2)

    assert result["outcome"] == PLANNING_LIMIT_REACHED
    assert result["summary"] == "The selection of stories was not approved after 2 tries."


def test_candidates_the_human_keeps_rejecting_end_the_planning():
    owner = product_owner(candidates=(CANDIDATES, ["SCRUM-1"]))

    result, _ = run(owner, FakeDeveloper(), ["yes", "no", "no"], max_iterations=2)

    assert result["outcome"] == PLANNING_LIMIT_REACHED
    assert result["summary"] == "The candidate stories were not approved after 2 tries."


def test_tasks_the_human_keeps_rejecting_end_the_planning():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Form again")])

    result, _ = run(product_owner(), developer, ["yes", "yes", "yes", "smaller", "smaller"], max_iterations=2)

    assert result["outcome"] == PLANNING_LIMIT_REACHED
    assert result["summary"] == "The tasks of SCRUM-1 were not approved after 2 tries."


def test_a_publication_without_json_goes_back_to_the_developer():
    developer = FakeDeveloper(
        estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Button")], publications=["I created the sprint."]
    )

    result, _ = run(product_owner(), developer, APPROVE_ALL)

    publish_calls = [call for call in developer.calls if call[0] == "publish_sprint"]
    assert len(publish_calls) == 2
    assert publish_calls[0][4] == ""
    assert "no valid JSON block" in publish_calls[1][4]
    assert result["outcome"] == COMPLETED


def test_the_planning_ends_when_the_developer_cannot_publish():
    developer = FakeDeveloper(
        estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Button")], publications=["Jira failed.", "Jira failed."]
    )

    result, _ = run(product_owner(), developer, APPROVE_ALL, max_iterations=2)

    assert result["outcome"] == PLANNING_LIMIT_REACHED
    assert result["summary"] == (
        "The Developer could not publish the sprint after 2 tries. "
        "Check the story tracker: part of the sprint may be published."
    )


def test_a_failed_developer_run_stops_the_step():
    failed = AgentResult(success=False, output="OpenCode did not finish within 600 seconds.")

    with pytest.raises(AgentFailed, match="did not finish"):
        run(product_owner(), FakeDeveloper(estimates=[failed]), ["yes", "yes"])


def test_the_developer_asks_while_estimating_and_goes_on_with_the_answers_in_the_same_attempt():
    developer = FakeDeveloper(estimates=[ASKS, SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    result, shown = run(product_owner(), developer, ["yes", "yes", [PYTHON], "yes", "yes", "yes"], max_questions=4)

    assert shown[2] == {"questions": [LANGUAGE]}
    assert developer.continued[1] == (
        "estimate", "s", [{"question": "Which language?", "answer": "Python", "unknown": False, "at": ANY}], 3
    )
    assert result["selection_iterations"] == 1 and result["outcome"] == COMPLETED
    recorded = steps(result["records"])
    start = recorded.index(("agent_run", "estimate"))
    assert recorded[start:start + 4] == [
        ("agent_run", "estimate"), ("human_answer", None), ("agent_run", "estimate"), ("agent_proposal", "selection")
    ]


def test_the_developer_asks_while_breaking_a_story_down():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form"), ASKS, tasks("Button")])

    result, shown = run(product_owner(), developer, ["yes", "yes", "yes", "yes", [PYTHON], "yes"], max_questions=4)

    assert shown[4] == {"questions": [LANGUAGE]}
    assert [(step, session, left) for step, session, _, left in developer.continued if step == "break_down"] == [
        ("break_down", "developer-session", 4), ("break_down", "developer-session", 4), ("break_down", "s", 3)
    ]
    assert result["outcome"] == COMPLETED


def test_without_questions_allowed_the_developer_gets_none_while_planning():
    developer = FakeDeveloper(estimates=[SELECTION], breakdowns=[tasks("Form"), tasks("Button")])

    run(product_owner(), developer, APPROVE_ALL)

    assert {left for *_, left in developer.continued} == {0}
