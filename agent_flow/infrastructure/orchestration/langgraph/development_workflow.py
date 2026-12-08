from collections.abc import Callable

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.types import Command

from agent_flow.application.ports import DevelopmentWorkflow, Finished, StepResult, WaitingForAnswer
from agent_flow.domain.development import Stage
from agent_flow.domain.question import Reply
from agent_flow.domain.records import Record
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import initial_implementation_state
from agent_flow.infrastructure.orchestration.langgraph.interrupts import asked_questions, pending_interrupt
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.prompts import DEVELOPER_ASKS

# The nodes that begin a stage; the other nodes stay in the current one.
STAGE_NODES = {
    "prepare_repo": Stage.PREPARE_REPO,
    "planner": Stage.PLAN,
    "coder": Stage.CODE,
    "pull_request_review": Stage.PULL_REQUEST_REVIEW,
}


class StageWatcher(BaseCallbackHandler):
    """Calls on_stage as soon as a node that begins a stage starts, also inside the subgraphs."""

    def __init__(self, on_stage: Callable[[Stage], None]):
        self.on_stage = on_stage

    def on_chain_start(self, serialized, inputs, *, metadata=None, **kwargs):
        node = (metadata or {}).get("langgraph_node")
        if kwargs.get("name") == node and node in STAGE_NODES:  # the node itself, not a route or writer inside it
            self.on_stage(STAGE_NODES[node])


class LangGraphDevelopmentWorkflow(DevelopmentWorkflow):
    """Runs the implementation graph; the development id is the LangGraph thread_id."""

    def __init__(self, graph):
        self.graph = graph

    def start(self, development_id: str, task_key: str, on_stage: Callable[[Stage], None]) -> StepResult:
        self._invoke(development_id, initial_implementation_state(task_key), on_stage)
        return self._result(development_id)

    def answer(self, development_id: str, reply: Reply, on_stage: Callable[[Stage], None]) -> StepResult:
        interrupt = pending_interrupt(self._snapshot(development_id))
        if interrupt is None:
            raise RuntimeError(f"Development {development_id!r} is not waiting for an answer")
        self._invoke(development_id, Command(resume={interrupt.id: reply}), on_stage)
        return self._result(development_id)

    def retry(self, development_id: str, on_stage: Callable[[Stage], None]) -> StepResult:
        self._invoke(development_id, None, on_stage)
        return self._result(development_id)

    def records(self, development_id: str) -> list[Record]:
        return self._snapshot(development_id).values.get("records", [])

    def pull_request(self, development_id: str) -> str | None:
        return pull_request_in(self._snapshot(development_id))

    def _invoke(self, development_id, graph_input, on_stage):
        self.graph.invoke(graph_input, {**self._config(development_id), "callbacks": [StageWatcher(on_stage)]})

    def _result(self, development_id) -> StepResult:
        snapshot = self._snapshot(development_id)
        if not snapshot.next:
            return Finished(outcome=snapshot.values["outcome"], summary=snapshot.values["summary"])
        interrupt = pending_interrupt(snapshot)
        if interrupt is None:
            raise RuntimeError(f"Development {development_id!r} stopped without a question")
        questions = asked_questions(interrupt.value)
        if questions:
            return WaitingForAnswer(DEVELOPER_ASKS, questions)
        return WaitingForAnswer(question=interrupt.value)

    def _snapshot(self, development_id):
        return self.graph.get_state(self._config(development_id), subgraphs=True)

    @staticmethod
    def _config(development_id):
        return {"configurable": {"thread_id": development_id}}


def pull_request_in(snapshot) -> str | None:
    """The pull request in the development's state: the finished one's, or the paused subgraph's while it waits."""
    finished = snapshot.values.get("development") or {}
    found = finished.get("pull_request") or snapshot.values.get("pull_request")
    if found:
        return found
    paused = next((task.state for task in snapshot.tasks if task.state is not None), None)
    return pull_request_in(paused) if paused is not None else None
