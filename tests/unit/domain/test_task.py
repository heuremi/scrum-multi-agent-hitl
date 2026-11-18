import pytest

from agent_flow.domain.task import InvalidIssueKeyError, is_task_branch, normalize_issue_key


def test_normalizes_the_issue_key():
    assert normalize_issue_key(" scrum-12 ") == "SCRUM-12"


@pytest.mark.parametrize("text", ["SCRUM", "12", "SCRUM 12", "-1", ""])
def test_rejects_text_that_is_not_an_issue_key(text):
    with pytest.raises(InvalidIssueKeyError):
        normalize_issue_key(text)


@pytest.mark.parametrize("branch", ["feature/SCRUM-1-login", "scrum-1", "SCRUM-1"])
def test_branch_of_the_task(branch):
    assert is_task_branch(branch, "SCRUM-1")


@pytest.mark.parametrize("branch", ["feature/SCRUM-12", "XSCRUM-1", "main", ""])
def test_branch_of_another_task(branch):
    assert not is_task_branch(branch, "SCRUM-1")
