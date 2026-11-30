from langgraph.checkpoint.memory import InMemorySaver

from agent_flow.domain.outcomes import REPO_NOT_READY, REPO_READY
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import (
    build_repo_preparation_graph,
    initial_repo_preparation_state,
)
from tests.fakes import FakeChatModel, FakeDeveloper, FakeWorkdir
from tests.helpers import run_with_replies


def build(workdir, max_iterations=3):
    classifier = FakeChatModel(default="CHANGES")
    return build_repo_preparation_graph(FakeDeveloper(), classifier, workdir, max_iterations, checkpointer=InMemorySaver())


def test_task_branch_confirmed_by_the_human():
    workdir = FakeWorkdir(branch="feature/SCRUM-1-login")

    result, questions = run_with_replies(build(workdir), initial_repo_preparation_state("SCRUM-1"), ["yes"])

    assert result["outcome"] == REPO_READY
    assert "ready on branch feature/SCRUM-1-login" in questions[0]
    assert [(record["kind"], record["action"]) for record in result["records"]] == [("agent_run", "prepare_repo")]


def test_empty_workdir_asks_for_the_url_and_clones():
    workdir = FakeWorkdir(is_root=False, branch="feature/SCRUM-1")
    url = "https://example.com/project.git"

    result, _ = run_with_replies(build(workdir), initial_repo_preparation_state("SCRUM-1"), [url, "yes"])

    assert workdir.cloned == [url]
    assert result["outcome"] == REPO_READY


def test_wrong_branch_asks_for_help_until_the_limit():
    workdir = FakeWorkdir(branch="main")

    result, questions = run_with_replies(
        build(workdir, max_iterations=2), initial_repo_preparation_state("SCRUM-1"), ["create the branch"]
    )

    assert "not a branch of SCRUM-1" in questions[0]
    assert result["outcome"] == REPO_NOT_READY
