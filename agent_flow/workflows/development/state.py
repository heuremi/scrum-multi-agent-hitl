from agent_flow.workflows.records import Recorded

# Values of DevelopmentState["outcome"], set by the final node that runs.
COMPLETED = "completed"
PLAN_LIMIT_REACHED = "plan_limit_reached"
CODE_LIMIT_REACHED = "code_limit_reached"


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
        "outcome": "",
        "summary": "",
        "records": [],
    }
