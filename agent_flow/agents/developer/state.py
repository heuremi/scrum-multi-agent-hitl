from typing import TypedDict


class DeveloperState(TypedDict):
    task: str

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


def initial_developer_state(task):
    return {
        "task": task,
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
    }
