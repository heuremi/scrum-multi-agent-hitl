from typing import TypedDict

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

import agent_flow.infrastructure.orchestration.langgraph.developer_step as developer_step_module
from agent_flow.domain.agent_run import AgentResult
from agent_flow.infrastructure.orchestration.langgraph.developer_step import developer_step
from agent_flow.infrastructure.orchestration.langgraph.records import RecordLog
from tests.helpers import run_with_replies

LANGUAGE = {"header": "Language", "question": "Which language?", "multi_select": False,
            "options": [{"label": "Python", "description": "A script."}, {"label": "Go", "description": "A binary."}]}
PYTHON = {"selected": ["Python"], "other": "", "unknown": False}
GO = {"selected": ["Go"], "other": "", "unknown": False}
ASKS = AgentResult(True, "", session="s", pending_questions=[LANGUAGE])
CONFIG = {"configurable": {"thread_id": "test-thread"}}


class StepState(TypedDict):
    output: str
    records: RecordLog


class ProcessDied(Exception):
    """Stands for the process dying while the Developer works."""


class DyingSaver(InMemorySaver):
    """Saves nothing from the save that holds ProcessDied on, like a process that died there, until it is revived."""

    dead = False

    def put(self, config, checkpoint, metadata, new_versions):
        return config if self.dead else super().put(config, checkpoint, metadata, new_versions)

    def put_writes(self, config, writes, task_id, task_path=""):
        self.dead = self.dead or any(isinstance(value, ProcessDied) for _, value in writes)
        if not self.dead:
            super().put_writes(config, writes, task_id, task_path)


def graph_with(call, max_questions=4, checkpointer=None):
    def step(state):
        result, records = developer_step("developer", "plan", call, None, max_questions)
        return {"output": result.output, "records": records}

    builder = StateGraph(StepState)
    builder.add_node("step", step)
    builder.add_edge(START, "step")
    builder.add_edge("step", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver())


def answer(graph, paused, reply):
    """Resume the pause by its id, as LangGraphDevelopmentWorkflow does."""
    return graph.invoke(Command(resume={paused["__interrupt__"][0].id: reply}), CONFIG)


def asks_then_fails_once(error):
    """A Developer call that asks, fails while it goes on, then writes the plan; it keeps every call it gets."""
    calls = []

    def call(session, answers, left):
        calls.append((session, answers, left))
        if len(calls) == 2:
            raise error
        return ASKS if len(calls) == 1 else AgentResult(True, "The plan.", session="s")

    return call, calls


def test_resuming_does_not_run_the_earlier_runs_again(monkeypatch):
    outputs, calls = [ASKS, ASKS, AgentResult(True, "The plan.", session="s")], []
    call = lambda session, answers, left: calls.append((session, answers, left)) or outputs[len(calls) - 1]
    stamps = iter(["t1", "t2", "t3"])
    monkeypatch.setattr(developer_step_module, "now", lambda: next(stamps))

    result, shown = run_with_replies(graph_with(call), {"output": "", "records": []}, [[PYTHON], [PYTHON]])

    assert len(calls) == 3 and result["output"] == "The plan."
    assert [(session, left) for session, _, left in calls] == [(None, 4), ("s", 3), ("s", 2)]
    assert [r["at"] for r in result["records"] if r["kind"] == "human_answer"] == ["t1", "t2"]


def test_a_retry_after_the_continuation_failed_goes_on_with_the_same_answers(monkeypatch):
    call, calls = asks_then_fails_once(RuntimeError("OpenCode failed."))
    stamps = iter(["t1", "t2"])
    monkeypatch.setattr(developer_step_module, "now", lambda: next(stamps))
    graph = graph_with(call)
    paused = graph.invoke({"output": "", "records": []}, CONFIG)
    with pytest.raises(RuntimeError):
        answer(graph, paused, [PYTHON])

    result = graph.invoke(None, CONFIG)  # what a retry does

    assert "__interrupt__" not in result and result["output"] == "The plan."
    assert [(session, left) for session, _, left in calls] == [(None, 4), ("s", 3), ("s", 3)]
    assert calls[2][1] == calls[1][1] and [item["answer"] for item in calls[2][1]] == ["Python"]
    assert [r["at"] for r in result["records"] if r["kind"] == "human_answer"] == ["t1"]


def test_after_a_restart_lost_the_answer_the_new_answer_reaches_the_developer():
    call, calls = asks_then_fails_once(ProcessDied())
    saver = DyingSaver()
    graph = graph_with(call, checkpointer=saver)
    paused = graph.invoke({"output": "", "records": []}, CONFIG)
    with pytest.raises(ProcessDied):
        answer(graph, paused, [PYTHON])  # the process dies while the Developer goes on with Python
    saver.dead = False  # the next process saves again

    paused = graph.invoke(None, CONFIG)  # the retry: the answer was not saved, so the Developer's questions wait again
    result = answer(graph, paused, [GO])

    assert paused["__interrupt__"][0].value == {"questions": [LANGUAGE]}
    assert len(calls) == 3 and result["output"] == "The plan."
    assert [item["answer"] for item in calls[2][1]] == ["Go"]
    assert [r["answer"] for r in result["records"] if r["kind"] == "human_answer"] == ["Go"]


def test_a_failed_run_ends_the_step_without_asking():
    failed = AgentResult(False, "OpenCode failed.", session="s", pending_questions=[LANGUAGE])

    result, shown = run_with_replies(graph_with(lambda *args: failed), {"output": "", "records": []}, [])

    assert shown == [] and result["output"] == "OpenCode failed."


def test_a_step_paused_by_an_older_version_resumes_with_the_fields_it_saved(monkeypatch):
    """A checkpoint keeps the Developer's result as a dict; one saved before a field was removed still has it."""
    old_asdict = developer_step_module.asdict
    monkeypatch.setattr(developer_step_module, "asdict", lambda result: {**old_asdict(result), "verdict": None})
    graph = graph_with(lambda session, answers, left: AgentResult(True, "The plan.") if answers else ASKS)
    paused = graph.invoke({"output": "", "records": []}, CONFIG)
    monkeypatch.setattr(developer_step_module, "asdict", old_asdict)

    result = answer(graph, paused, [PYTHON])

    assert result["output"] == "The plan."
