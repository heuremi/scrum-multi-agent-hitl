import pytest

from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import new_story
from agent_flow.domain.story_run import RunStatus
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.__main__ import (
    converse,
    parse_args,
    start,
)
from tests.fakes import FakeStoryTracker, FakeStoryWorkflow, reviewed, waiting

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def service(*steps, generated=True):
    workflow = FakeStoryWorkflow(steps)
    backlogs = MemoryBacklogRepository()
    if generated:
        backlogs.save(Backlog("b1", "Write the stories", "Context", [new_story(1, DRAFT)]))
    return UserStories(backlogs, workflow, FakeStoryTracker(), "this-machine", lambda job: job()), workflow


def test_parse_args_reads_each_flow():
    assert parse_args(["generate", "--context", "c.md", "--instruction", "Write"]).flow == "generate"
    assert parse_args(["add", "--request", "log out"]).request == "log out"
    assert parse_args(["refine", "--story", "US-1", "--feedback", "SSO"]).story == "US-1"
    for command in ["resume", "abandon", "show"]:
        assert parse_args([command]).flow == command


def test_parse_args_needs_a_flow():
    with pytest.raises(SystemExit):
        parse_args([])


def test_start_generates_the_backlog(tmp_path):
    stories, workflow = service(reviewed(), generated=False)
    context = tmp_path / "context.md"
    context.write_text("A course platform", encoding="utf-8")

    start(stories, parse_args(["generate", "--context", str(context), "--instruction", "Write"]))

    assert workflow.calls[0][0] == "generate"
    assert workflow.calls[0][2].context == "A course platform"


def test_start_runs_the_chosen_flow():
    stories, workflow = service(reviewed(), reviewed())

    start(stories, parse_args(["add", "--request", "log out"]))
    start(stories, parse_args(["refine", "--story", "US-1", "--feedback", "SSO"]))

    assert [call[0] for call in workflow.calls] == ["add", "refine"]


def test_start_resumes_the_run_of_the_backlog():
    stories, workflow = service(RuntimeError("API down"), reviewed())
    stories.add("log out")

    start(stories, parse_args(["resume"]))

    assert workflow.calls[1][0] == "retry"


def test_converse_passes_each_reply_until_the_run_finishes(capsys):
    stories, workflow = service(waiting("First?"), waiting("Second?"), reviewed())
    replies = iter(["one", "two"])

    stories.add("log out")
    run = converse(stories, ask=lambda _: next(replies))

    assert run.status == RunStatus.FINISHED
    assert [call[2] for call in workflow.calls[1:]] == ["one", "two"]
    assert "First?" in capsys.readouterr().out
