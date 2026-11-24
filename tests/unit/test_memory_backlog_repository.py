import pytest

from agent_flow.domain.backlog import Backlog, BacklogNotFound
from agent_flow.domain.story_run import Flow, RunStatus
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository


def backlog():
    return Backlog(id="b1", instruction="Write the stories", context="Context")


def test_get_fails_for_an_unknown_backlog():
    with pytest.raises(BacklogNotFound):
        MemoryBacklogRepository().get("b1")


def test_get_returns_the_saved_backlog():
    backlogs = MemoryBacklogRepository()
    backlogs.save(backlog())
    assert backlogs.get("b1") == backlog()


def test_changes_are_kept_only_after_save():
    backlogs = MemoryBacklogRepository()
    backlogs.save(backlog())

    loaded = backlogs.get("b1")
    loaded.context = "New context"

    assert backlogs.get("b1").context == "Context"
    backlogs.save(loaded)
    assert backlogs.get("b1").context == "New context"


def test_the_runs_are_saved_with_the_backlog():
    backlogs = MemoryBacklogRepository()
    saved = backlog()
    saved.start_run("r1", Flow.ADD).wait_for_answer("Who uses it?")
    backlogs.save(saved)

    run = backlogs.get("b1").current_run()

    assert (run.id, run.status, run.question) == ("r1", RunStatus.WAITING, "Who uses it?")
