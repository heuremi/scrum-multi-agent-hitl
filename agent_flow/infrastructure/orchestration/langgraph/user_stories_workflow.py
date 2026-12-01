from langgraph.types import Command

from agent_flow.application.ports import StoriesReviewed, StoryStep, StoryWorkflow, WaitingForAnswer
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.question import Reply
from agent_flow.domain.records import Record
from agent_flow.domain.story import UserStory
from agent_flow.domain.story_run import Flow
from agent_flow.infrastructure.orchestration.langgraph.interrupts import (
    asked_questions,
    failed_step,
    pending_interrupt,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import (
    initial_add_state,
    initial_generate_state,
    initial_refine_state,
    prompts,
)


class LangGraphStoryWorkflow(StoryWorkflow):
    """Runs the user stories graph; the run id is the LangGraph thread_id."""

    def __init__(self, graph):
        self.graph = graph

    def generate(self, run_id: str, backlog: Backlog) -> StoryStep:
        return self._start(run_id, initial_generate_state(backlog))

    def add(self, run_id: str, backlog: Backlog, request: str) -> StoryStep:
        return self._start(run_id, initial_add_state(backlog, request))

    def refine(self, run_id: str, backlog: Backlog, story: UserStory) -> StoryStep:
        return self._start(run_id, initial_refine_state(backlog, story))

    def answer(self, run_id: str, reply: Reply) -> StoryStep:
        interrupt = pending_interrupt(self._snapshot(run_id))
        if interrupt is None:
            raise RuntimeError(f"Run {run_id!r} is not waiting for an answer")
        self.graph.invoke(Command(resume={interrupt.id: reply}), self._config(run_id))
        return self._result(run_id)

    def retry(self, run_id: str) -> StoryStep:
        snapshot = self._snapshot(run_id)
        if snapshot.next and (failed_step(snapshot) or pending_interrupt(snapshot) is None):
            self.graph.invoke(None, self._config(run_id))
        return self._result(run_id)

    def records(self, run_id: str) -> list[Record]:
        return self._snapshot(run_id).values.get("records", [])

    def _start(self, run_id, state) -> StoryStep:
        self.graph.invoke(state, self._config(run_id))
        return self._result(run_id)

    def _result(self, run_id) -> StoryStep:
        snapshot = self._snapshot(run_id)
        if not snapshot.next:
            values = snapshot.values
            reviewed, published = values["in_review"], values.get("published", {})
            product_goal = values.get("product_goal", "")
            if values["flow"] == Flow.REFINE:
                return StoriesReviewed(values["context"], [], reviewed, published, product_goal)
            return StoriesReviewed(values["context"], reviewed, [], published, product_goal)
        interrupt = pending_interrupt(snapshot)
        if interrupt is None:
            raise RuntimeError(f"Run {run_id!r} stopped without a question")
        questions = asked_questions(interrupt.value)
        if questions:
            return WaitingForAnswer(prompts.PRODUCT_OWNER_ASKS, questions)
        return WaitingForAnswer(question=interrupt.value)

    def _snapshot(self, run_id):
        return self.graph.get_state(self._config(run_id), subgraphs=True)

    @staticmethod
    def _config(run_id):
        return {"configurable": {"thread_id": run_id}}
