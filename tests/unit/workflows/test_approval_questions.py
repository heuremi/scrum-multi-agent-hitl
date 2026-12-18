from agent_flow.infrastructure.orchestration.langgraph.workflows.development import prompts as development
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import prompts as repo_preparation
from tests.fakes import PULL_REQUEST

# The tasks screen shows «Aprobar» when a question has it (frontend/src/tasks/status.ts).
APPROVAL_PHRASE = 'Reply "yes"'


def test_the_questions_that_wait_for_an_approval_ask_for_yes():
    questions = [
        development.plan_review_question("plan"),
        development.code_review_question("summary", True),
        development.code_review_question("error", False),
        repo_preparation.review_question("detail", "output", True),
    ]

    assert all(APPROVAL_PHRASE in question for question in questions)


def test_the_other_questions_do_not():
    questions = [
        repo_preparation.help_question("detail", "output", True),
        repo_preparation.repo_url_question("/w", "", ""),
        repo_preparation.repo_url_question("/w", "url", "error"),
        repo_preparation.changes_question("M a.py"),
        development.pull_request_review_question(PULL_REQUEST, "", ""),
        development.pull_request_review_question(PULL_REQUEST, "", development.unfinished_delivery_note("cut")),
        development.pull_request_review_question(PULL_REQUEST, "unknown", "GITHUB_PAT is not set in .env."),
        development.pull_request_lookup_question("GITHUB_PAT is not set in .env."),
    ]

    assert not any(APPROVAL_PHRASE in question for question in questions)
