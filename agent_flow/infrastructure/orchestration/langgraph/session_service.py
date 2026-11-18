import uuid

from langgraph.types import Command

from agent_flow.application.ports import FINISHED, NOT_FOUND, STOPPED, WAITING, SessionService, SessionStatus


class LangGraphSessionService(SessionService):
    def __init__(self, graph, initial_state):
        self.graph = graph
        self.initial_state = initial_state

    def _config(self, thread_id):
        return {"configurable": {"thread_id": thread_id}}

    def _snapshot(self, thread_id):
        return self.graph.get_state(self._config(thread_id), subgraphs=True)

    def _pending_interrupt(self, snapshot):
        """Return the question waiting in the deepest subgraph, or None."""
        for task in snapshot.tasks:
            if task.state is not None:
                return self._pending_interrupt(task.state)
        interrupts = [item for task in snapshot.tasks for item in task.interrupts]
        return interrupts[0] if interrupts else None

    def status(self, thread_id):
        snapshot = self._snapshot(thread_id)

        if snapshot.next:
            interrupt = self._pending_interrupt(snapshot)
            if interrupt is None:
                return SessionStatus(thread_id, STOPPED)
            return SessionStatus(thread_id, WAITING, question=interrupt.value)

        values = snapshot.values
        if values:
            return SessionStatus(thread_id, FINISHED, outcome=values["outcome"], summary=values["summary"])

        return SessionStatus(thread_id, NOT_FOUND)

    def start(self, issue_key):
        thread_id = str(uuid.uuid4())
        self.graph.invoke(self.initial_state(issue_key), self._config(thread_id))
        return self.status(thread_id)

    def resume(self, thread_id, reply=None):
        snapshot = self._snapshot(thread_id)
        if not snapshot.next:
            raise ValueError(f"Session {thread_id!r} has nothing to resume")

        interrupt = self._pending_interrupt(snapshot)
        if interrupt is None:
            command = None  # STOPPED: run the stopped step again
        elif reply is None:
            raise ValueError(f"Session {thread_id!r} is waiting for a reply")
        else:
            command = Command(resume={interrupt.id: reply})  # only this question can take the reply

        self.graph.invoke(command, self._config(thread_id))
        return self.status(thread_id)

    def records(self, thread_id):
        snapshot = self._snapshot(thread_id)
        if snapshot.next or not snapshot.values:
            raise ValueError(f"Session {thread_id!r} has not finished")
        return snapshot.values["records"]
