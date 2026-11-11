import os

from agent_flow.agents.developer import prompts
from agent_flow.agents.developer.state import (
    CODE_LIMIT_REACHED,
    COMPLETED,
    PLAN_LIMIT_REACHED,
    DeveloperState,
)
from agent_flow.config import DEVELOPER_MAX_ITERATIONS
from agent_flow.shared.human_review import make_human_review
from agent_flow.shared.ports import ChatModel, CodeRunner


def make_planner(code_runner: CodeRunner):
    def planner(state: DeveloperState):
        message = prompts.plan_message(state["task"], state["plan"], state["plan_feedback"])
        success, output = code_runner.run("plan", message, 300)
        return {"plan": output, "plan_success": success, "plan_iterations": state["plan_iterations"] + 1}

    return planner


def make_coder(code_runner: CodeRunner):
    def coder(state: DeveloperState):
        message = prompts.code_message(state["task"], state["plan"], state["coder_output"], state["code_feedback"])
        success, output = code_runner.run("build", message, 600)
        return {"coder_output": output, "code_success": success, "code_iterations": state["code_iterations"] + 1}

    return coder


def make_plan_review(classifier: ChatModel | None = None):
    return make_human_review(
        lambda state: prompts.plan_review_question(state["plan"]),
        approved_key="plan_approved",
        feedback_key="plan_feedback",
        classifier=classifier,
    )


def make_code_review(workdir, classifier: ChatModel | None = None):
    def question(state: DeveloperState):
        return prompts.code_review_question(state["coder_output"], state["code_success"], workdir, os.listdir(workdir))

    return make_human_review(question, approved_key="code_approved", feedback_key="code_feedback", classifier=classifier)


def completed(state: DeveloperState):
    return {"outcome": COMPLETED, "summary": "The plan and the code were approved."}


def badly_specified(state: DeveloperState):
    return {
        "outcome": PLAN_LIMIT_REACHED,
        "summary": f"The plan was not approved after {DEVELOPER_MAX_ITERATIONS} tries. The task may be badly specified.",
    }


def review_limit_reached(state: DeveloperState):
    return {
        "outcome": CODE_LIMIT_REACHED,
        "summary": f"The code was not approved after {DEVELOPER_MAX_ITERATIONS} reviews.",
    }
