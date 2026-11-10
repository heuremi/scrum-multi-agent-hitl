from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.config import CHECKPOINT_BACKEND


def get_checkpointer(backend=CHECKPOINT_BACKEND):
    """Return the checkpointer that stores every session (thread_id).
    """
    if backend == "memory":
        return InMemorySaver()
    raise ValueError(f"Unknown checkpoint backend: {backend!r}")
