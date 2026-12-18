from langgraph.types import interrupt

from agent_flow.application.ports import ChatModel, Developer, PullRequests, PullRequestUnreadable, TaskTracker
from agent_flow.domain.outcomes import (
    CODE_LIMIT_REACHED,
    COMMIT_FAILED,
    COMPLETED,
    PLAN_LIMIT_REACHED,
    PULL_REQUEST_CLOSED,
)
from agent_flow.domain.pull_request import PullRequestVerdict, decide, requested_changes
from agent_flow.domain.records import pull_request_check_record
from agent_flow.infrastructure.orchestration.langgraph.developer_step import developer_step
from agent_flow.infrastructure.orchestration.langgraph.human_review import make_human_review
from agent_flow.infrastructure.orchestration.langgraph.records import now, run_agent
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.state import DevelopmentState

AGENT = "developer"


def make_planner(developer: Developer, max_questions: int):
    def planner(state: DevelopmentState):
        result, records = developer_step(
            AGENT,
            "plan",
            lambda session, answers, left: developer.plan(state["task"], state["plan_feedback"], session, answers, left),
            state["developer_session"],
            max_questions,
        )
        return {
            "plan": result.output,
            "plan_success": result.success,
            "plan_iterations": state["plan_iterations"] + 1,
            "developer_session": result.session,
            "records": records,
        }

    return planner


def make_coder(developer: Developer, max_questions: int):
    def coder(state: DevelopmentState):
        result, records = developer_step(
            AGENT,
            "code",
            lambda session, answers, left: developer.code(state["task"], state["code_feedback"], session, answers, left),
            state["developer_session"],
            max_questions,
        )
        return {
            "coder_output": result.output,
            "code_success": result.success,
            "code_iterations": state["code_iterations"] + 1,
            "developer_session": result.session,
            "records": records,
        }

    return coder


def make_plan_review(classifier: ChatModel):
    return make_human_review(
        lambda state: prompts.plan_review_question(state["plan"]),
        approved_key="plan_approved",
        feedback_key="plan_feedback",
        classifier=classifier,
        stage="plan",
    )


def make_code_review(classifier: ChatModel):
    def question(state: DevelopmentState):
        return prompts.code_review_question(state["coder_output"], state["code_success"])

    return make_human_review(
        question, approved_key="code_approved", feedback_key="code_feedback", classifier=classifier, stage="code"
    )


def make_deliver(developer: Developer):
    def deliver(state: DevelopmentState):
        result, record = run_agent(AGENT, "commit", lambda: developer.commit(state["developer_session"]))
        update = {
            "pull_request": result.pull_request or state.get("pull_request"),  # get: states saved before it existed
            "developer_session": result.session,
            "records": [record],
        }
        if not result.success:
            summary = "The plan and the code were approved, but they were not delivered in a pull request.\n\n"
            update |= {"outcome": COMMIT_FAILED, "summary": summary + result.output}
        return update

    return deliver


def make_pull_request_review():
    def pull_request_review(state: DevelopmentState):
        """Wait until the author says the pull request was reviewed; the reply itself is not used."""
        # get: a development saved before the pull request review has no verdict nor check yet
        interrupt(
            prompts.pull_request_review_question(
                state["pull_request"], state.get("pull_request_verdict", ""), state.get("pull_request_check", "")
            )
        )
        return {}

    return pull_request_review


def make_check_pull_request(developer: Developer, pull_requests: PullRequests, tracker: TaskTracker):
    def check_pull_request(state: DevelopmentState):
        """The verdict comes from the pull request read by code; the Developer only acts on it."""
        at, address = now(), state["pull_request"]
        try:
            pull_request = pull_requests.read(address)
        except PullRequestUnreadable as error:
            return checked(at, address, PullRequestVerdict.UNKNOWN, str(error))
        decision = decide(pull_request)
        verdict = decision.verdict
        if verdict == PullRequestVerdict.PENDING:
            return checked(at, address, verdict, decision.reason)
        if verdict == PullRequestVerdict.CLOSED:
            summary = prompts.pull_request_summary(verdict, address)
            return checked(at, address, verdict, "") | {"outcome": PULL_REQUEST_CLOSED, "summary": summary}
        if verdict == PullRequestVerdict.CHANGES_REQUESTED:
            result, runs = try_agent(
                "list_requested_changes",
                lambda: developer.list_requested_changes(state["task"], address, state["developer_session"]),
            )
            listed = result.output.strip() if result and result.success else ""
            feedback = listed or requested_changes(pull_request)
            update = with_runs(checked(at, address, verdict, feedback), runs, result, state)
            return update | {"code_feedback": feedback, "code_iterations": 0, "code_approved": False}
        result, runs = try_agent("move_to_done", lambda: developer.move_to_done(state["task"], state["developer_session"]))
        summary = prompts.pull_request_summary(verdict, address, tracker_note(tracker, state["task"]))
        update = with_runs(checked(at, address, verdict, ""), runs, result, state)
        return update | {"outcome": COMPLETED, "summary": summary}

    return check_pull_request


def checked(at, address, verdict, check):
    return {
        "pull_request_verdict": verdict.value,
        "pull_request_check": check,
        "records": [pull_request_check_record(at, address, verdict)],
    }


def try_agent(action, call):
    """The Developer's run and its record; (None, []) when it could not run: nothing after the check depends on it."""
    try:
        result, run = run_agent(AGENT, action, call)
    except Exception:
        return None, []
    return result, [run]


def with_runs(update, runs, result, state):
    session = (result.session if result else None) or state["developer_session"]
    return {**update, "records": update["records"] + runs, "developer_session": session}


def tracker_note(tracker: TaskTracker, task):
    """A warning when the task is not done in the tracker; the task is completed anyway."""
    try:
        done = tracker.is_done(task)
    except Exception as error:
        return prompts.tracker_unreadable_note(error)
    return "" if done else prompts.NOT_DONE_NOTE


def make_badly_specified(max_iterations):
    def badly_specified(state: DevelopmentState):
        return {
            "outcome": PLAN_LIMIT_REACHED,
            "summary": f"The plan was not approved after {max_iterations} tries. The task may be badly specified.",
        }

    return badly_specified


def make_review_limit_reached(max_iterations):
    def review_limit_reached(state: DevelopmentState):
        return {
            "outcome": CODE_LIMIT_REACHED,
            "summary": f"The code was not approved after {max_iterations} reviews.",
        }

    return review_limit_reached
