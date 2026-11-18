from agent_flow.domain.review import DONE, LIMIT_REACHED, RETRY, decide_after_attempt
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.state import DevelopmentState


def make_plan_route(max_iterations):
    targets = {DONE: "coder", LIMIT_REACHED: "badly_specified", RETRY: "planner"}

    def plan_route(state: DevelopmentState):
        return targets[decide_after_attempt(state["plan_approved"], state["plan_iterations"], max_iterations)]

    return plan_route


def make_code_route(max_iterations):
    targets = {DONE: "completed", LIMIT_REACHED: "review_limit_reached", RETRY: "coder"}

    def code_route(state: DevelopmentState):
        return targets[decide_after_attempt(state["code_approved"], state["code_iterations"], max_iterations)]

    return code_route
