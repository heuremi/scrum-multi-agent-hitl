from agent_flow.agents.developer import Developer
from agent_flow.config import DEVELOPMENT_MAX_ITERATIONS
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.development import prompts
from agent_flow.workflows.development.state import (
    CODE_LIMIT_REACHED,
    COMPLETED,
    PLAN_LIMIT_REACHED,
    DevelopmentState,
)
from agent_flow.workflows.human_review import make_human_review
from agent_flow.workflows.records import run_agent

AGENT = "developer"


def make_planner(developer: Developer):
    def planner(state: DevelopmentState):
        result, record = run_agent(
            AGENT, "plan", lambda: developer.plan(state["task"], state["plan_feedback"], state["developer_session"])
        )
        return {
            "plan": result.output,
            "plan_success": result.success,
            "plan_iterations": state["plan_iterations"] + 1,
            "developer_session": result.session,
            "records": [record],
        }

    return planner


def make_coder(developer: Developer):
    def coder(state: DevelopmentState):
        result, record = run_agent(
            AGENT, "code", lambda: developer.code(state["task"], state["code_feedback"], state["developer_session"])
        )
        return {
            "coder_output": result.output,
            "code_success": result.success,
            "code_iterations": state["code_iterations"] + 1,
            "developer_session": result.session,
            "records": [record],
        }

    return coder


def make_plan_review(classifier: ChatModel | None = None):
    return make_human_review(
        lambda state: prompts.plan_review_question(state["plan"]),
        approved_key="plan_approved",
        feedback_key="plan_feedback",
        classifier=classifier,
        stage="plan",
    )


def make_code_review(classifier: ChatModel | None = None):
    def question(state: DevelopmentState):
        return prompts.code_review_question(state["coder_output"], state["code_success"])

    return make_human_review(
        question, approved_key="code_approved", feedback_key="code_feedback", classifier=classifier, stage="code"
    )


def make_completed(developer: Developer):
    def completed(state: DevelopmentState):
        result, record = run_agent(AGENT, "commit", lambda: developer.commit(state["developer_session"]))
        return {
            "outcome": COMPLETED,
            "summary": "The plan and the code were approved.\n\n" + result.output,
            "developer_session": result.session,
            "records": [record],
        }

    return completed


def badly_specified(state: DevelopmentState):
    return {
        "outcome": PLAN_LIMIT_REACHED,
        "summary": f"The plan was not approved after {DEVELOPMENT_MAX_ITERATIONS} tries. The task may be badly specified.",
    }


def review_limit_reached(state: DevelopmentState):
    return {
        "outcome": CODE_LIMIT_REACHED,
        "summary": f"The code was not approved after {DEVELOPMENT_MAX_ITERATIONS} reviews.",
    }
