from langgraph.types import Command

from agent_flow.application.ports import DevelopmentWorkflow, Finished, StepResult, WaitingForAnswer
from agent_flow.domain.records import Record
from agent_flow.infrastructure.orchestration.langgraph.ceremonies.implementation import initial_implementation_state


class LangGraphDevelopmentWorkflow(DevelopmentWorkflow):
    """Runs the implementation graph; the development id is the LangGraph thread_id."""

    def __init__(self, graph):
        self.graph = graph

    def start(self, development_id: str, task_key: str) -> StepResult:
        self._invoke(development_id, initial_implementation_state(task_key))
        return self._result(development_id)

    def answer(self, development_id: str, answer: str) -> StepResult:
        interrupt = pending_interrupt(self._snapshot(development_id))
        if interrupt is None:
            raise RuntimeError(f"Development {development_id!r} is not waiting for an answer")
        self._invoke(development_id, Command(resume={interrupt.id: answer}))  # only this question takes the answer
        return self._result(development_id)

    def retry(self, development_id: str) -> StepResult:
        self._invoke(development_id, None)  # repeats the step from the last checkpoint
        return self._result(development_id)

    def records(self, development_id: str) -> list[Record]:
        return self._snapshot(development_id).values["records"]

    def _invoke(self, development_id, graph_input):
        self.graph.invoke(graph_input, self._config(development_id))

    def _result(self, development_id) -> StepResult:
        snapshot = self._snapshot(development_id)
        if not snapshot.next:
            return Finished(outcome=snapshot.values["outcome"], summary=snapshot.values["summary"])
        interrupt = pending_interrupt(snapshot)
        if interrupt is None:
            raise RuntimeError(f"Development {development_id!r} stopped without a question")
        return WaitingForAnswer(question=interrupt.value)

    def _snapshot(self, development_id):
        return self.graph.get_state(self._config(development_id), subgraphs=True)

    @staticmethod
    def _config(development_id):
        return {"configurable": {"thread_id": development_id}}


def pending_interrupt(snapshot):
    """The question waiting in the deepest subgraph, or None."""
    for task in snapshot.tasks:
        if task.state is not None:
            return pending_interrupt(task.state)
    interrupts = [item for task in snapshot.tasks for item in task.interrupts]
    return interrupts[0] if interrupts else None
