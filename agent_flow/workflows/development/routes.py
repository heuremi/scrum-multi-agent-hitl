from agent_flow.config import DEVELOPMENT_MAX_ITERATIONS
from agent_flow.workflows.development.state import DevelopmentState


def plan_route(state: DevelopmentState):
    if state["plan_approved"]:
        return "coder"
    if state["plan_iterations"] >= DEVELOPMENT_MAX_ITERATIONS:
        return "badly_specified"
    return "planner"


def code_route(state: DevelopmentState):
    if state["code_approved"]:
        return "completed"
    if state["code_iterations"] >= DEVELOPMENT_MAX_ITERATIONS:
        return "review_limit_reached"
    return "coder"
