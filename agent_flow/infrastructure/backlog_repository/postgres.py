from dataclasses import asdict

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from agent_flow.application.ports import BacklogRepository
from agent_flow.domain.backlog import Backlog, BacklogNotFound
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS backlogs (
        id           text PRIMARY KEY,
        instruction  text NOT NULL,
        context      text NOT NULL,
        stories      jsonb NOT NULL,
        runs         jsonb NOT NULL DEFAULT '[]',
        created_at   timestamptz NOT NULL DEFAULT now(),
        updated_at   timestamptz NOT NULL DEFAULT now()
    )
    """,
    "ALTER TABLE backlogs ADD COLUMN IF NOT EXISTS runs jsonb NOT NULL DEFAULT '[]'",
)

SELECT = "SELECT id, instruction, context, stories, runs FROM backlogs WHERE id = %s"

UPSERT = """
    INSERT INTO backlogs (id, instruction, context, stories, runs)
    VALUES (%(id)s, %(instruction)s, %(context)s, %(stories)s, %(runs)s)
    ON CONFLICT (id) DO UPDATE
        SET instruction = EXCLUDED.instruction,
            context = EXCLUDED.context,
            stories = EXCLUDED.stories,
            runs = EXCLUDED.runs,
            updated_at = now()
"""


class PostgresBacklogRepository(BacklogRepository):
    """One row per backlog in the team database; its stories and runs are JSON lists."""

    def __init__(self, uri: str):
        self.uri = uri

    def setup(self):
        """Create the table, or add the columns it is missing."""
        with self._connect() as connection:
            for statement in SCHEMA:
                connection.execute(statement)

    def get(self, backlog_id):
        with self._connect() as connection:
            row = connection.execute(SELECT, (backlog_id,)).fetchone()
        if row is None:
            raise BacklogNotFound(backlog_id)
        return to_backlog(row)

    def save(self, backlog):
        with self._connect() as connection:
            connection.execute(UPSERT, as_row(backlog))

    def _connect(self):
        return psycopg.connect(self.uri, row_factory=dict_row)


def as_row(backlog: Backlog) -> dict:
    return {
        "id": backlog.id,
        "instruction": backlog.instruction,
        "context": backlog.context,
        "stories": Jsonb(backlog.stories),
        "runs": Jsonb([asdict(run) for run in backlog.runs]),
    }


def to_backlog(row: dict) -> Backlog:
    runs = [{**run, "flow": Flow(run["flow"]), "status": RunStatus(run["status"])} for run in row["runs"]]
    return Backlog(
        id=row["id"],
        instruction=row["instruction"],
        context=row["context"],
        stories=row["stories"],
        runs=[StoryRun(**run) for run in runs],
    )
