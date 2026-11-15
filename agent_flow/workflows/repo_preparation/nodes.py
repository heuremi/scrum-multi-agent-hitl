import re

from langgraph.types import interrupt

from agent_flow.agents.developer import Developer
from agent_flow.shared.git import current_branch, is_git_root, uncommitted_changes
from agent_flow.shared.human_review import make_human_review
from agent_flow.shared.ports import ChatModel
from agent_flow.workflows.repo_preparation import prompts
from agent_flow.workflows.repo_preparation.state import REPO_NOT_READY, REPO_READY, RepoPreparationState


def check_repo(workdir, task):
    """Return (ready, detail): ready when workdir is a repo root on a branch of the task."""
    if not is_git_root(workdir):
        return False, f"{workdir} is not the root of a Git repository."

    branch = current_branch(workdir)
    if not re.search(re.escape(task) + r"(?!\d)", branch, re.IGNORECASE):
        return False, f"The current branch ({branch or 'none'}) is not a branch of {task}."

    return True, f"The repository is ready on branch {branch}."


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
        _, output, session = developer.prepare_repo(state["task"], state["feedback"], state["developer_session"])
        ready, detail = check_repo(workdir, state["task"])
        return {
            "preparer_output": output,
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
        lambda state: prompts.review_question(state["repo_detail"], state["preparer_output"]),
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
    reply = interrupt(prompts.help_question(state["repo_detail"], state["preparer_output"]))
    return {"feedback": reply}
