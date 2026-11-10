from langgraph.graph import END

from agent_flow.agents.developer.state import DeveloperState
from agent_flow.config import DEVELOPER_MAX_ITERATIONS


def plan_route(state: DeveloperState):
    if state["plan_approved"]:
        return "coder"
    if state["plan_iterations"] >= DEVELOPER_MAX_ITERATIONS:
        return "badly_specified"
    return "planner"


def code_route(state: DeveloperState):
    if state["code_approved"]:
        return END
    if state["code_iterations"] >= DEVELOPER_MAX_ITERATIONS:
        return "review_limit_reached"
    return "coder"
