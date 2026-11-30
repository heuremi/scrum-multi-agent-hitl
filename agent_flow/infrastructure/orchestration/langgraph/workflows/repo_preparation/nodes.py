from langgraph.types import interrupt

from agent_flow.application.ports import ChatModel, Developer, Workdir
from agent_flow.domain.outcomes import REPO_NOT_READY, REPO_READY
from agent_flow.domain.task import is_task_branch
from agent_flow.infrastructure.orchestration.langgraph.human_review import make_human_review
from agent_flow.infrastructure.orchestration.langgraph.records import run_agent
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation.state import RepoPreparationState

AGENT = "developer"


def check_repo(workdir: Workdir, task):
    """Return (ready, detail): ready when the workdir is a repo root on a branch of the task."""
    if not workdir.is_repository_root():
        return False, f"{workdir.path} is not the root of a Git repository."

    branch = workdir.current_branch()
    if not is_task_branch(branch, task):
        return False, f"The current branch ({branch or 'none'}) is not a branch of {task}."

    return True, f"The repository is ready on branch {branch}."


def make_ask_repo_url(workdir: Workdir):
    def ask_repo_url(state: RepoPreparationState):
        reply = interrupt(prompts.repo_url_question(workdir.path, state["repo_url"], state["clone_error"]))
        return {"repo_url": reply.strip()}

    return ask_repo_url


def make_clone_repo(workdir: Workdir):
    def clone_repo(state: RepoPreparationState):
        success, message = workdir.clone(state["repo_url"])
        error = "" if success else message
        return {
            "clone_error": error,
            "repo_detail": prompts.clone_failed(state["repo_url"], error) if error else "",
        }

    return clone_repo


def make_changes_check(workdir: Workdir):
    def changes_check(state: RepoPreparationState):
        changes = workdir.uncommitted_changes()
        if changes == "":
            return {}

        reply = interrupt(prompts.changes_question(changes))
        return {"feedback": prompts.changes_feedback(changes, reply)}

    return changes_check


def make_preparer(developer: Developer, workdir: Workdir):
    def preparer(state: RepoPreparationState):
        result, record = run_agent(
            AGENT, "prepare_repo", lambda: developer.prepare_repo(state["task"], state["feedback"], state["developer_session"])
        )
        ready, detail = check_repo(workdir, state["task"])
        return {
            "preparer_output": result.output,
            "preparer_success": result.success,
            "developer_session": result.session,
            "repo_ready": ready,
            "repo_detail": detail,
            "iterations": state["iterations"] + 1,
            "outcome": REPO_NOT_READY,
            "summary": detail + "\n\n" + result.output,
            "records": [record],
        }

    return preparer


def make_repo_review(classifier: ChatModel):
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


def make_repo_limit_reached(max_iterations):
    def repo_limit_reached(state: RepoPreparationState):
        reason = "The branch was not confirmed." if state["repo_ready"] else state["repo_detail"]
        return {
            "outcome": REPO_NOT_READY,
            "summary": f"The repository was not prepared after {max_iterations} attempts. {reason}",
        }

    return repo_limit_reached
