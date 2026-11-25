from agent_flow.domain.review import DONE, LIMIT_REACHED, RETRY, decide_after_attempt
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.state import PlanningState

LIMIT_NODE = "limit_reached"


def make_proposal_route(iterations_key: str, max_iterations: int, review: str, again: str):
    """After an agent proposes: to the human when the rules found nothing, otherwise back to the agent."""

    def proposal_route(state: PlanningState):
        if not state["problems"]:
            return review
        return LIMIT_NODE if state[iterations_key] >= max_iterations else again

    return proposal_route


def make_review_route(approved_key: str, iterations_key: str, max_iterations: int, done: str, again: str):
    targets = {DONE: done, LIMIT_REACHED: LIMIT_NODE, RETRY: again}

    def review_route(state: PlanningState):
        return targets[decide_after_attempt(state[approved_key], state[iterations_key], max_iterations)]

    return review_route


def more_stories(state: PlanningState):
    return "break_down" if state["story_index"] < len(state["selection"]["selected"]) else "completed"
