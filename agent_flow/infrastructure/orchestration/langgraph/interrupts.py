from langgraph.types import interrupt

from agent_flow.domain.question import Answer, Question

QUESTIONS = "questions"


def pending_interrupt(snapshot):
    """The question waiting in the deepest subgraph, or None."""
    interrupts = [item for task in deepest_tasks(snapshot) for item in task.interrupts]
    return interrupts[0] if interrupts else None


def failed_step(snapshot) -> bool:
    """Whether the step of the deepest subgraph failed; a question it holds may be already answered, so a retry runs it."""
    return any(task.error is not None for task in deepest_tasks(snapshot))


def deepest_tasks(snapshot):
    for task in snapshot.tasks:
        if task.state is not None:
            return deepest_tasks(task.state)
    return snapshot.tasks


def ask_human(questions: list[Question]) -> list[Answer]:
    """Pause the flow with an agent's questions; the human's answers come back when the flow resumes."""
    return interrupt({QUESTIONS: questions})


def asked_questions(value) -> list[Question]:
    """The questions of a pause made by ask_human, or [] for a question asked as text."""
    return value[QUESTIONS] if isinstance(value, dict) else []
