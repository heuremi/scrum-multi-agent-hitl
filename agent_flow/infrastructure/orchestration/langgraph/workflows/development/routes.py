from langgraph.graph import END

from agent_flow.domain.outcomes import COMMIT_FAILED
from agent_flow.domain.pull_request import PullRequestVerdict
from agent_flow.domain.review import DONE, LIMIT_REACHED, RETRY, decide_after_attempt
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.state import DevelopmentState


def make_plan_route(max_iterations):
    targets = {DONE: "coder", LIMIT_REACHED: "badly_specified", RETRY: "planner"}

    def plan_route(state: DevelopmentState):
        return targets[decide_after_attempt(state["plan_approved"], state["plan_iterations"], max_iterations)]

    return plan_route


def make_code_route(max_iterations):
    targets = {DONE: "deliver", LIMIT_REACHED: "review_limit_reached", RETRY: "coder"}

    def code_route(state: DevelopmentState):
        return targets[decide_after_attempt(state["code_approved"], state["code_iterations"], max_iterations)]

    return code_route


def delivery_route(state: DevelopmentState):
    if state["outcome"] == COMMIT_FAILED:
        return END
    return "pull_request_lookup_failed" if state.get("pull_request_lookup") else "pull_request_review"


PULL_REQUEST_TARGETS = {
    PullRequestVerdict.APPROVED: END,
    PullRequestVerdict.MERGED_WITHOUT_APPROVAL: END,
    PullRequestVerdict.CLOSED: END,
    PullRequestVerdict.CHANGES_REQUESTED: "coder",
    PullRequestVerdict.PENDING: "pull_request_review",
    PullRequestVerdict.UNKNOWN: "pull_request_review",
}


def pull_request_route(state: DevelopmentState):
    return PULL_REQUEST_TARGETS[PullRequestVerdict(state["pull_request_verdict"])]
