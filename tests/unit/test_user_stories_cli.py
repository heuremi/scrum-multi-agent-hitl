import pytest

from agent_flow.application.use_cases.user_stories import StoriesSaved, StoryRunFailed, UserStories
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import new_story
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


def service(*steps):
    workflow = FakeStoryWorkflow(steps)
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", [new_story(1, DRAFT)]))
    return UserStories(backlogs, workflow, FakeStoryTracker()), workflow


def test_parse_args_reads_each_flow():
    assert parse_args(["generate", "--context", "c.md", "--instruction", "Write"]).flow == "generate"
    assert parse_args(["add", "--backlog", "b1", "--request", "log out"]).request == "log out"
    assert parse_args(["refine", "--backlog", "b1", "--story", "US-1", "--feedback", "SSO"]).story == "US-1"
    assert parse_args(["show", "--backlog", "b1"]).backlog == "b1"


def test_parse_args_needs_a_flow():
    with pytest.raises(SystemExit):
        parse_args([])


def test_start_runs_the_chosen_flow(tmp_path):
    stories, workflow = service(waiting(), waiting(), waiting())
    context = tmp_path / "context.md"
    context.write_text("A course platform", encoding="utf-8")

    start(stories, parse_args(["generate", "--context", str(context), "--instruction", "Write"]))
    start(stories, parse_args(["add", "--backlog", "b1", "--request", "log out"]))
    start(stories, parse_args(["refine", "--backlog", "b1", "--story", "US-1", "--feedback", "SSO"]))

    assert [call[0] for call in workflow.calls] == ["generate", "add", "refine"]
    assert workflow.calls[0][2].context == "A course platform"


def test_converse_passes_each_reply_until_the_stories_are_saved(capsys):
    stories, workflow = service(waiting("First?"), waiting("Second?"), reviewed())
    replies = iter(["one", "two"])

    run = converse(stories, stories.add("b1", "log out"), ask=lambda _: next(replies))

    assert isinstance(run.step, StoriesSaved)
    assert [call[2] for call in workflow.calls[1:]] == ["one", "two"]
    assert "First?" in capsys.readouterr().out


def test_resume_retries_the_run():
    stories, workflow = service(waiting())

    start(stories, parse_args(["resume", "--run", "run-1"]))

    assert workflow.calls == [("retry", "run-1")]


def test_stopping_at_a_question_tells_which_run_to_resume():
    stories, _ = service(waiting("First?"))
    run = stories.add("b1", "log out")

    def stop(_):
        raise KeyboardInterrupt

    with pytest.raises(StoryRunFailed) as stopped:
        converse(stories, run, ask=stop)

    assert stopped.value.run_id == run.id
