import psycopg
from psycopg.rows import dict_row

from agent_flow.application.ports import DevelopmentHistory
from agent_flow.domain.development import DevelopmentEvent, EventKind

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS development_events (
        id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        development_id  text NOT NULL,  -- developments.id
        kind            text NOT NULL,
        title           text NOT NULL,
        detail          text NOT NULL,
        created_at      timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS development_events_in_order ON development_events (development_id, id)",
)

INSERT = """
    INSERT INTO development_events (development_id, kind, title, detail)
    VALUES (%(development_id)s, %(kind)s, %(title)s, %(detail)s)
"""

# The position of an event is its place in the development; the events of one development are added one at a time.
SELECT = """
    SELECT kind, title, detail FROM development_events
    WHERE development_id = %s ORDER BY id OFFSET %s
"""


class PostgresDevelopmentHistory(DevelopmentHistory):
    """The history of every development in the team database, so every member sees it."""

    def __init__(self, uri: str):
        self.uri = uri
        self._followed: str | None = None

    def setup(self):
        """Create the table and its index if they do not exist."""
        with self._connect() as connection:
            for statement in SCHEMA:
                connection.execute(statement)

    def follow(self, development_id):
        self._followed = development_id

    def add(self, development_id, event):
        with self._connect() as connection:
            connection.execute(INSERT, as_row(development_id, event))

    def add_agent_event(self, event: DevelopmentEvent) -> None:
        """Called by the developer agent while it works, from the thread that runs the step."""
        if self._followed is not None:
            self.add(self._followed, event)

    def events(self, development_id, start=0):
        with self._connect() as connection:
            rows = connection.execute(SELECT, (development_id, start)).fetchall()
        return [DevelopmentEvent(EventKind(row["kind"]), row["title"], row["detail"]) for row in rows]

    def _connect(self):
        return psycopg.connect(self.uri, row_factory=dict_row)


def as_row(development_id: str, event: DevelopmentEvent) -> dict:
    """Postgres text cannot hold NUL characters, which a tool output may have."""
    return {
        "development_id": development_id,
        "kind": event.kind.value,
        "title": event.title.replace("\x00", ""),
        "detail": event.detail.replace("\x00", ""),
    }
