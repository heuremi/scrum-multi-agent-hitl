from langgraph.types import interrupt

from agent_flow.domain.question import Answer, Question

QUESTIONS = "questions"


def pending_interrupt(snapshot):
    """The question waiting in the deepest subgraph, or None.

    A task that failed after the human answered still holds its question, already answered: it waits for a retry.
    """
    for task in snapshot.tasks:
        if task.state is not None:
            return pending_interrupt(task.state)
    interrupts = [item for task in snapshot.tasks if task.error is None for item in task.interrupts]
    return interrupts[0] if interrupts else None


def ask_human(questions: list[Question]) -> list[Answer]:
    """Pause the flow with an agent's questions; the human's answers come back when the flow resumes."""
    return interrupt({QUESTIONS: questions})


def asked_questions(value) -> list[Question]:
    """The questions of a pause made by ask_human, or [] for a question asked as text."""
    return value[QUESTIONS] if isinstance(value, dict) else []
