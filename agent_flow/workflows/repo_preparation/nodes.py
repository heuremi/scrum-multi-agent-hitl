import re

from langgraph.types import interrupt

from agent_flow.agents.developer import Developer
from agent_flow.config import REPO_PREPARATION_MAX_ITERATIONS
from agent_flow.shared.git import clone, current_branch, is_git_root, uncommitted_changes
from agent_flow.shared.human_review import make_human_review
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.repo_preparation import prompts
from agent_flow.workflows.repo_preparation.state import REPO_NOT_READY, REPO_READY, RepoPreparationState


def check_repo(workdir, task):
    """Return (ready, detail): ready when workdir is a repo root on a branch of the task."""
    if not is_git_root(workdir):
        return False, f"{workdir} is not the root of a Git repository."

    branch = current_branch(workdir)
    if not re.search(r"(?<![A-Za-z0-9])" + re.escape(task) + r"(?!\d)", branch, re.IGNORECASE):
        return False, f"The current branch ({branch or 'none'}) is not a branch of {task}."

    return True, f"The repository is ready on branch {branch}."


def make_ask_repo_url(workdir):
    def ask_repo_url(state: RepoPreparationState):
        reply = interrupt(prompts.repo_url_question(workdir, state["repo_url"], state["clone_error"]))
        return {"repo_url": reply.strip()}

    return ask_repo_url


def make_clone_repo(workdir):
    def clone_repo(state: RepoPreparationState):
        success, message = clone(state["repo_url"], workdir)
        error = "" if success else message
        return {
            "clone_error": error,
            "repo_detail": prompts.clone_failed(state["repo_url"], error) if error else "",
            "iterations": state["iterations"] + 1,
        }

    return clone_repo


def make_changes_check(workdir):
    def changes_check(state: RepoPreparationState):
        changes = uncommitted_changes(workdir)
        if changes == "":
            return {}

        reply = interrupt(prompts.changes_question(changes))
        return {"feedback": prompts.changes_feedback(changes, reply)}

    return changes_check


def make_preparer(developer: Developer, workdir):
    def preparer(state: RepoPreparationState):
        success, output, session = developer.prepare_repo(state["task"], state["feedback"], state["developer_session"])
        ready, detail = check_repo(workdir, state["task"])
        return {
            "preparer_output": output,
            "preparer_success": success,
            "developer_session": session,
            "repo_ready": ready,
            "repo_detail": detail,
            "iterations": state["iterations"] + 1,
            "outcome": REPO_NOT_READY,
            "summary": detail + "\n\n" + output,
        }

    return preparer


def make_repo_review(classifier: ChatModel | None = None):
    review = make_human_review(
        lambda state: prompts.review_question(state["repo_detail"], state["preparer_output"], state["preparer_success"]),
        approved_key="repo_approved",
        feedback_key="feedback",
        classifier=classifier,
    )

    def repo_review(state: RepoPreparationState):
        update = review(state)
        if update["repo_approved"]:
            update["outcome"] = REPO_READY
        return update

    return repo_review


def human_help(state: RepoPreparationState):
    reply = interrupt(prompts.help_question(state["repo_detail"], state["preparer_output"], state["preparer_success"]))
    return {"feedback": reply}


def repo_limit_reached(state: RepoPreparationState):
    reason = "The branch was not confirmed." if state["repo_ready"] else state["repo_detail"]
    return {
        "outcome": REPO_NOT_READY,
        "summary": f"The repository was not prepared after {REPO_PREPARATION_MAX_ITERATIONS} attempts. {reason}",
    }
