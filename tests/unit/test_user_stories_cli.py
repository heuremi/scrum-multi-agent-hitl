import pytest

from agent_flow.application.use_cases.user_stories import UserStories
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import new_story
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.__main__ import (
    converse,
    parse_args,
    report,
    start,
)
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from tests.fakes import QUESTION, FakeStoryWorkflow, reviewed, waiting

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
        kickoff = StoryRun("g0", "b1", Flow.GENERATE, "this-machine", status=RunStatus.FINISHED)
        backlogs.save(Backlog("b1", "Write the stories", "Context", [new_story(1, DRAFT)], runs=[kickoff]))
    return UserStories(backlogs, workflow, "this-machine", lambda job: job()), workflow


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


def test_resume_of_a_waiting_run_goes_back_to_its_question():
    stories, workflow = service(waiting("Who uses it?"))
    stories.add("log out")

    run = start(stories, parse_args(["resume"]))

    assert run.question == "Who uses it?"
    assert len(workflow.calls) == 1


def test_report_prints_the_summary_of_a_finished_run(capsys):
    report(StoryRun("r1", "b1", Flow.ADD, "this-machine", status=RunStatus.FINISHED, summary="US-2: saved as FAKE-1"))
    assert "US-2: saved as FAKE-1" in capsys.readouterr().out


def test_report_exits_saying_how_to_continue_a_stopped_run():
    with pytest.raises(SystemExit) as stopped:
        report(StoryRun("r1", "b1", Flow.ADD, "this-machine", status=RunStatus.STOPPED))
    assert "resume" in str(stopped.value)


def test_converse_passes_each_reply_until_the_run_finishes(capsys):
    stories, workflow = service(waiting("First?"), waiting("Second?"), reviewed())
    replies = iter(["one", "two"])

    stories.add("log out")
    run = converse(stories, ask=lambda _: next(replies))

    assert run.status == RunStatus.FINISHED
    assert [call[2] for call in workflow.calls[1:]] == ["one", "two"]
    assert "First?" in capsys.readouterr().out


def test_converse_asks_each_question_with_options_until_the_choice_fits(capsys):
    stories, workflow = service(waiting("The Product Owner asks:", [QUESTION]), reviewed())
    replies = iter(["9", "1, 2", "3", "Only the staff"])

    stories.add("log out")
    run = converse(stories, ask=lambda _: next(replies))

    assert run.status == RunStatus.FINISHED
    assert workflow.calls[1][2] == [{"selected": [], "other": "Only the staff", "unknown": False}]
    out = capsys.readouterr().out
    assert "[Users] Who books the rooms?" in out
    assert "4. I don't know" in out
