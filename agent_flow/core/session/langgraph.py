import uuid

from langgraph.types import Command

from agent_flow.core.graph import build_graph
from agent_flow.core.issue_key import normalize_issue_key
from agent_flow.core.session.contract import FINISHED, NOT_FOUND, WAITING, SessionStatus
from agent_flow.core.state import initial_state as project_initial_state


class LangGraphSessionService:
    def __init__(self, graph=None, initial_state=project_initial_state):
        if graph is None:
            graph = build_graph()
        self.graph = graph
        self.initial_state = initial_state

    def _config(self, thread_id):
        return {"configurable": {"thread_id": thread_id}}

    def status(self, thread_id):
        snapshot = self.graph.get_state(self._config(thread_id))

        if snapshot.next:
            interrupts = [item for task in snapshot.tasks for item in task.interrupts]
            question = interrupts[0].value if interrupts else None
            return SessionStatus(thread_id, WAITING, question=question)

        values = snapshot.values
        if values:
            return SessionStatus(thread_id, FINISHED, outcome=values["outcome"], summary=values["summary"])

        return SessionStatus(thread_id, NOT_FOUND)

    def start(self, issue_key):
        key = normalize_issue_key(issue_key)
        thread_id = str(uuid.uuid4())
        self.graph.invoke(self.initial_state(key), self._config(thread_id))
        return self.status(thread_id)

    def resume(self, thread_id, reply):
        if self.status(thread_id).state != WAITING:
            raise ValueError(f"Session {thread_id!r} is not waiting for a reply")

        self.graph.invoke(Command(resume=reply), self._config(thread_id))
        return self.status(thread_id)
