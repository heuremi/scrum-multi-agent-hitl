import json

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import new_story
from agent_flow.domain.story_run import Flow
from agent_flow.infrastructure.repository.postgres.backlog import as_row, to_backlog

DRAFT = {
    "as_a": "student",
    "i_want": "to log in",
    "so_that": "I see my courses",
    "acceptance_criteria": ["Login works"],
    "source": "context",
    "open_questions": [],
}


def stored(row):
    """What Postgres gives back: the jsonb columns as plain JSON."""
    return {**row, "stories": json.loads(json.dumps(row["stories"].obj)), "runs": json.loads(json.dumps(row["runs"].obj))}


def test_a_backlog_comes_back_the_same_from_its_row():
    backlog = Backlog("b1", "Write the stories", "A course platform", [new_story(1, DRAFT)])
    backlog.product_goal = "Students follow their courses in one place."
    backlog.start_run("r1", Flow.GENERATE, "this-machine").finish()
    run = backlog.start_run("r2", Flow.REFINE, "this-machine")
    run.save_stories(["US-1"], "")
    run.stop()

    assert to_backlog(stored(as_row(backlog))) == backlog
