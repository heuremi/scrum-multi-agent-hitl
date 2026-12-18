from agent_flow.infrastructure.orchestration.langgraph.records import Recorded


class DevelopmentState(Recorded):
    task: str
    developer_session: str | None

    plan: str
    plan_success: bool
    plan_feedback: str
    plan_iterations: int
    plan_approved: bool

    coder_output: str
    code_success: bool
    code_feedback: str
    code_iterations: int
    code_approved: bool

    delivery_output: str
    delivery_succeeded: bool
    pull_request_lookup: str  # why the pull request of the branch could not be looked for; "" when it was
    pull_request: str | None
    pull_request_verdict: str
    pull_request_check: str
    outcome: str
    summary: str


def initial_development_state(task):
    return {
        "task": task,
        "developer_session": None,
        "plan": "",
        "plan_success": False,
        "plan_feedback": "",
        "plan_iterations": 0,
        "plan_approved": False,
        "coder_output": "",
        "code_success": False,
        "code_feedback": "",
        "code_iterations": 0,
        "code_approved": False,
        "delivery_output": "",
        "delivery_succeeded": False,
        "pull_request_lookup": "",
        "pull_request": None,
        "pull_request_verdict": "",
        "pull_request_check": "",
        "outcome": "",
        "summary": "",
        "records": [],
    }
