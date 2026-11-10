import os

from langgraph.types import interrupt

from agent_flow.config import MAX_ITERATIONS, WORKDIR
from agent_flow.shared.approval import is_approved
from agent_flow.shared.opencode import OpenCodeRunner
from agent_flow.state import State

code_runner = OpenCodeRunner()


def planner(state: State):
    message = "Make an implementation plan for: " + state["task"] + ". Do not implement anything, only the plan."

    if state["plan_feedback"] != "":
        message = message + "\n\nThis was your previous plan:\n" + state["plan"] + "\n\nThe human asked for these changes:\n" + state["plan_feedback"]

    success, output = code_runner.run("plan", message, 300)
    return {"plan": output, "plan_success": success, "plan_iterations": state["plan_iterations"] + 1}


def human_plan_review(state: State):
    reply = interrupt("Proposed plan:\n" + state["plan"] + "\nDo you approve it, or what would you change?")
    if is_approved(reply):
        return {"plan_approved": True}
    return {"plan_approved": False, "plan_feedback": reply}


def coder(state: State):
    message = "Implement this task: " + state["task"] + "\n\nFollow this approved plan:\n" + state["plan"]

    if state["code_feedback"] != "":
        message = message + "\n\nYou already implemented a version (the files are in the folder). This was your previous answer:\n" + state["coder_output"] + "\n\nThe human asked for these changes:\n" + state["code_feedback"]

    success, output = code_runner.run("build", message, 600)
    return {"coder_output": output, "code_success": success, "code_iterations": state["code_iterations"] + 1}


def human_code_review(state: State):
    if state["code_success"]:
        title = "OpenCode finished. This is its answer:"
    else:
        title = "WARNING: OpenCode failed. This is the error:"

    files = ", ".join(os.listdir(WORKDIR))
    reply = interrupt(title + "\n" + state["coder_output"] + "\n\nFiles in " + WORKDIR + ": " + files + "\nDo you approve it, or what would you change?")

    if is_approved(reply):
        return {"code_approved": True}
    return {"code_approved": False, "code_feedback": reply}


def badly_specified(state: State):
    print("The plan was not approved after", MAX_ITERATIONS, "tries. The task may be badly specified.")
    return {}


def review_limit_reached(state: State):
    print("The code was not approved after", MAX_ITERATIONS, "reviews.")
    return {}
