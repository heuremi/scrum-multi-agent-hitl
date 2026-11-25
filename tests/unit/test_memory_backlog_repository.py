from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story_run import Flow, RunStatus
from agent_flow.infrastructure.backlog_repository.memory import MemoryBacklogRepository


def backlog():
    return Backlog(id="b1", instruction="Write the stories", context="Context")


def test_get_returns_none_before_the_backlog_is_saved():
    assert MemoryBacklogRepository().get() is None


def test_get_returns_the_saved_backlog():
    backlogs = MemoryBacklogRepository()
    backlogs.save(backlog())
    assert backlogs.get() == backlog()


def test_changes_are_kept_only_after_save():
    backlogs = MemoryBacklogRepository()
    backlogs.save(backlog())

    loaded = backlogs.get()
    loaded.context = "New context"

    assert backlogs.get().context == "Context"
    backlogs.save(loaded)
    assert backlogs.get().context == "New context"


def test_the_runs_are_saved_with_the_backlog():
    backlogs = MemoryBacklogRepository()
    saved = backlog()
    saved.start_run("r1", Flow.ADD, "this-machine").wait_for_answer("Who uses it?")
    backlogs.save(saved)

    run = backlogs.get().current_run()

    assert (run.id, run.status, run.question) == ("r1", RunStatus.WAITING, "Who uses it?")
