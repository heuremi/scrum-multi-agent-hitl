from collections.abc import Callable
from dataclasses import asdict, fields

from langgraph.func import task

from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.question import AskedQuestion, answered
from agent_flow.domain.records import Record, answer_record
from agent_flow.infrastructure.orchestration.langgraph.interrupts import ask_human
from agent_flow.infrastructure.orchestration.langgraph.records import now, run_agent

# Runs the Developer with (session, answers, questions_left).
DeveloperCall = Callable[[str | None, list[AskedQuestion] | None, int], AgentResult[str]]


def developer_step(
    agent: str, action: str, call: DeveloperCall, session: str | None, max_questions: int
) -> tuple[AgentResult[str], list[Record]]:
    """Run a Developer step, pausing for the human's answers each time it asks."""
    # On resume LangGraph runs the node again: the Developer and the clock are called only inside tasks, in the same order.
    records, asked, answers = [], 0, None
    while True:
        data = _run(agent, action, call, session, answers, max(0, max_questions - asked)).result()
        result = result_from(data["result"])
        records.append(data["record"])
        if not (result.success and result.pending_questions):
            return result, records
        replies = ask_human(result.pending_questions)
        answers = answered(result.pending_questions, replies, _now().result())
        records += [answer_record(None, item) for item in answers]
        asked += len(answers)
        session = result.session


@task
def _run(
    agent: str,
    action: str,
    call: DeveloperCall,
    session: str | None,
    answers: list[AskedQuestion] | None,
    questions_left: int,
) -> dict:
    result, record = run_agent(agent, action, lambda: call(session, answers, questions_left))
    return {"result": asdict(result), "record": record}


def result_from(saved: dict) -> AgentResult[str]:
    """The result a task saved; fields that an older version saved and this one no longer has are left out."""
    known = {field.name for field in fields(AgentResult)}
    return AgentResult(**{name: value for name, value in saved.items() if name in known})


@task
def _now() -> str:
    return now()
