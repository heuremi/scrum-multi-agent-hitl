import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from agent_flow.application.ports import BacklogRepository
from agent_flow.domain.backlog import Backlog, BacklogNotFound

SCHEMA = """
    CREATE TABLE IF NOT EXISTS backlogs (
        id           text PRIMARY KEY,
        instruction  text NOT NULL,
        context      text NOT NULL,
        stories      jsonb NOT NULL,
        created_at   timestamptz NOT NULL DEFAULT now(),
        updated_at   timestamptz NOT NULL DEFAULT now()
    )
"""

SELECT = "SELECT id, instruction, context, stories FROM backlogs WHERE id = %s"

UPSERT = """
    INSERT INTO backlogs (id, instruction, context, stories)
    VALUES (%(id)s, %(instruction)s, %(context)s, %(stories)s)
    ON CONFLICT (id) DO UPDATE
        SET instruction = EXCLUDED.instruction,
            context = EXCLUDED.context,
            stories = EXCLUDED.stories,
            updated_at = now()
"""


class PostgresBacklogRepository(BacklogRepository):
    """One row per backlog in the team database; its stories are a JSON list."""

    def __init__(self, uri: str):
        self.uri = uri

    def setup(self):
        """Create the table if it does not exist."""
        with self._connect() as connection:
            connection.execute(SCHEMA)

    def get(self, backlog_id):
        with self._connect() as connection:
            row = connection.execute(SELECT, (backlog_id,)).fetchone()
        if row is None:
            raise BacklogNotFound(backlog_id)
        return Backlog(**row)

    def save(self, backlog):
        with self._connect() as connection:
            connection.execute(
                UPSERT,
                {
                    "id": backlog.id,
                    "instruction": backlog.instruction,
                    "context": backlog.context,
                    "stories": Jsonb(backlog.stories),
                },
            )

    def _connect(self):
        return psycopg.connect(self.uri, row_factory=dict_row)
