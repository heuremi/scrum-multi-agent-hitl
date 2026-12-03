from datetime import date

from langgraph.types import Command

from agent_flow.application.ports import Finished, PlanningWorkflow, PublishedSprint, StepResult, WaitingForAnswer
from agent_flow.domain.question import Reply
from agent_flow.domain.records import Record
from agent_flow.domain.sprint_plan import BacklogItem
from agent_flow.infrastructure.orchestration.langgraph.interrupts import asked_questions, pending_interrupt
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning import initial_planning_state
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.prompts import developer_asks


class LangGraphPlanningWorkflow(PlanningWorkflow):
    """Runs the planning graph; the planning id is the LangGraph thread_id."""

    def __init__(self, graph):
        self.graph = graph

    def start(
        self,
        planning_id: str,
        backlog: list[BacklogItem],
        capacity: int,
        sprint_name: str,
        sprint_start: date,
        sprint_end: date,
        product_goal: str,
    ) -> StepResult:
        state = initial_planning_state(
            backlog, capacity, sprint_name, sprint_start.isoformat(), sprint_end.isoformat(), product_goal
        )
        self._invoke(planning_id, state)
        return self._result(planning_id)

    def answer(self, planning_id: str, reply: Reply) -> StepResult:
        interrupt = pending_interrupt(self._snapshot(planning_id))
        if interrupt is None:
            raise RuntimeError(f"Planning {planning_id!r} is not waiting for an answer")
        self._invoke(planning_id, Command(resume={interrupt.id: reply}))  # only this question takes the answer
        return self._result(planning_id)

    def retry(self, planning_id: str) -> StepResult:
        self._invoke(planning_id, None)  # repeats the step from the last checkpoint
        return self._result(planning_id)

    def records(self, planning_id: str) -> list[Record]:
        return self._values(planning_id)["records"]

    def publication(self, planning_id: str) -> PublishedSprint | None:
        values = self._values(planning_id)
        publication = values.get("publication")
        if publication is None:
            return None
        return PublishedSprint(
            publication["sprint_id"],
            publication["stories"],
            date.fromisoformat(values["sprint_start"]),
            date.fromisoformat(values["sprint_end"]),
        )

    def _invoke(self, planning_id, graph_input):
        self.graph.invoke(graph_input, self._config(planning_id))

    def _result(self, planning_id) -> StepResult:
        snapshot = self._snapshot(planning_id)
        if not snapshot.next:
            return Finished(outcome=snapshot.values["outcome"], summary=snapshot.values["summary"])
        interrupt = pending_interrupt(snapshot)
        if interrupt is None:
            raise RuntimeError(f"Planning {planning_id!r} stopped without a question")
        questions = asked_questions(interrupt.value)
        if questions:
            return WaitingForAnswer(developer_asks(snapshot.values), questions)
        return WaitingForAnswer(question=interrupt.value)

    def _values(self, planning_id) -> dict:
        return self._snapshot(planning_id).values

    def _snapshot(self, planning_id):
        return self.graph.get_state(self._config(planning_id), subgraphs=True)

    @staticmethod
    def _config(planning_id):
        return {"configurable": {"thread_id": planning_id}}
