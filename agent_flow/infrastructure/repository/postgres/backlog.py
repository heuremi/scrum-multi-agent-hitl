from dataclasses import asdict

from psycopg.types.json import Jsonb

from agent_flow.application.ports import BacklogRepository
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun
from agent_flow.infrastructure.repository.postgres.database import connect, create_schema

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
    "ALTER TABLE backlogs ADD COLUMN IF NOT EXISTS product_goal text NOT NULL DEFAULT ''",
)

SELECT = "SELECT id, instruction, context, stories, runs, product_goal FROM backlogs ORDER BY created_at LIMIT 1"

UPSERT = """
    INSERT INTO backlogs (id, instruction, context, stories, runs, product_goal)
    VALUES (%(id)s, %(instruction)s, %(context)s, %(stories)s, %(runs)s, %(product_goal)s)
    ON CONFLICT (id) DO UPDATE
        SET instruction = EXCLUDED.instruction,
            context = EXCLUDED.context,
            stories = EXCLUDED.stories,
            runs = EXCLUDED.runs,
            product_goal = EXCLUDED.product_goal,
            updated_at = now()
"""


class PostgresBacklogRepository(BacklogRepository):
    """The backlog is the only row of the group's database; its stories and runs are JSON lists."""

    def __init__(self, uri: str):
        self.uri = uri

    def setup(self):
        """Create the table, or add the columns it is missing."""
        create_schema(self.uri, SCHEMA)

    def get(self):
        with connect(self.uri) as connection:
            row = connection.execute(SELECT).fetchone()
        return to_backlog(row) if row else None

    def save(self, backlog):
        with connect(self.uri) as connection:
            connection.execute(UPSERT, as_row(backlog))


def as_row(backlog: Backlog) -> dict:
    return {
        "id": backlog.id,
        "instruction": backlog.instruction,
        "context": backlog.context,
        "stories": Jsonb(backlog.stories),
        "runs": Jsonb([asdict(run) for run in backlog.runs]),
        "product_goal": backlog.product_goal,
    }


def to_backlog(row: dict) -> Backlog:
    runs = [{**run, "flow": Flow(run["flow"]), "status": RunStatus(run["status"])} for run in row["runs"]]
    return Backlog(
        id=row["id"],
        instruction=row["instruction"],
        context=row["context"],
        stories=row["stories"],
        runs=[StoryRun(**run) for run in runs],
        product_goal=row["product_goal"],
    )
