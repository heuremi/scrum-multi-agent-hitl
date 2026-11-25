import json

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.application.ports import Finished, WaitingForAnswer
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.infrastructure.orchestration.langgraph.planning_workflow import LangGraphPlanningWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning import build_planning_graph
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.nodes import AgentFailed
from tests.fakes import FakeChatModel, FakeDeveloper, FakeProductOwner

BACKLOG = [{"key": "SCRUM-1", "summary": "Log in", "description": "", "story_points": None}]
GOAL = "Users can log in."
SELECTION = "```json\n" + json.dumps({"story_points": {"SCRUM-1": 3}, "selected": ["SCRUM-1"]}) + "\n```"
TASKS = "```json\n" + json.dumps(
    {"tasks": [{"summary": "Form", "description": "", "acceptance_criteria": ["Shows fields"], "hours": 4}]}
) + "\n```"


def build_workflow(developer):
    graph = build_planning_graph(
        FakeProductOwner(goals=[GOAL], candidates=[["SCRUM-1"]]),
        developer,
        FakeChatModel(default="CHANGES"),
        3,
        checkpointer=InMemorySaver(),
    )
    return LangGraphPlanningWorkflow(graph)


def test_a_planning_runs_step_by_step_and_gives_the_approved_plan():
    workflow = build_workflow(FakeDeveloper(estimates=[SELECTION], breakdowns=[TASKS]))

    results = [workflow.start("p1", BACKLOG, 5)]
    while isinstance(results[-1], WaitingForAnswer):
        results.append(workflow.answer("p1", "yes"))

    assert len(results) == 5  # goal, candidates, selection and tasks reviews, then the end
    assert results[-1] == Finished(COMPLETED, "The sprint plan was approved (stories: 1, tasks: 1).")
    assert workflow.sprint_plan("p1") == {
        "goal": "Users can log in.",
        "stories": [
            {
                "key": "SCRUM-1",
                "story_points": 3.0,
                "tasks": [{"summary": "Form", "description": "", "acceptance_criteria": ["Shows fields"], "hours": 4.0}],
            }
        ],
    }
    assert len(workflow.records("p1")) == 10


def test_retry_repeats_a_step_that_failed():
    failed = AgentResult(success=False, output="OpenCode was not found in PATH.")
    workflow = build_workflow(FakeDeveloper(estimates=[failed, SELECTION], breakdowns=[TASKS]))
    workflow.start("p1", BACKLOG, 5)
    workflow.answer("p1", "yes")  # the goal

    with pytest.raises(AgentFailed):
        workflow.answer("p1", "yes")  # the candidates, then the estimate fails

    result = workflow.retry("p1")

    assert isinstance(result, WaitingForAnswer)
    assert result.question.startswith("The Developer gave story points")
