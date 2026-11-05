from typing import TypedDict


class State(TypedDict):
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
