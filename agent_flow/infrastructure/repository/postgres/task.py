from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from agent_flow.application.ports import TaskRepository
from agent_flow.domain.development import Development, MachineBusy, Stage, Status
from agent_flow.domain.task import Task, TaskInProgress
from agent_flow.infrastructure.repository.postgres.database import connect, create_schema

ONE_DEVELOPMENT_PER_TASK = "one_development_per_task"
ONE_OPEN_DEVELOPMENT_PER_MACHINE = "one_open_development_per_machine"

# The open statuses are the ones in domain.development.OPEN; 'completed' is domain.outcomes.COMPLETED.
SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS developments (
        id          text PRIMARY KEY,  -- the LangGraph adapter uses it as thread_id
        task_key    text NOT NULL,
        machine     text NOT NULL,
        status      text NOT NULL,
        stage       text,
        question    text,
        outcome     text,
        summary     text,
        created_at  timestamptz NOT NULL DEFAULT now(),
        updated_at  timestamptz NOT NULL DEFAULT now()
    )
    """,
    "ALTER TABLE developments ADD COLUMN IF NOT EXISTS stage text",
    "ALTER TABLE developments ADD COLUMN IF NOT EXISTS questions jsonb NOT NULL DEFAULT '[]'",
    "ALTER TABLE developments ADD COLUMN IF NOT EXISTS pull_request text",
    f"""
    CREATE UNIQUE INDEX IF NOT EXISTS {ONE_DEVELOPMENT_PER_TASK} ON developments (task_key)
        WHERE status IN ('running', 'waiting', 'stopped') OR outcome = 'completed'
    """,
    f"""
    CREATE UNIQUE INDEX IF NOT EXISTS {ONE_OPEN_DEVELOPMENT_PER_MACHINE} ON developments (machine)
        WHERE status IN ('running', 'waiting', 'stopped')
    """,
)

COLUMNS = "id, task_key, machine, status, stage, question, questions, outcome, summary, pull_request"

UPSERT = f"""
    INSERT INTO developments ({COLUMNS})
    VALUES (%(id)s, %(task_key)s, %(machine)s, %(status)s, %(stage)s, %(question)s, %(questions)s, %(outcome)s, %(summary)s, %(pull_request)s)
    ON CONFLICT (id) DO UPDATE
        SET status = EXCLUDED.status,
            stage = EXCLUDED.stage,
            question = EXCLUDED.question,
            questions = EXCLUDED.questions,
            outcome = EXCLUDED.outcome,
            summary = EXCLUDED.summary,
            pull_request = EXCLUDED.pull_request,
            updated_at = now()
        WHERE (developments.status, developments.stage, developments.question, developments.questions, developments.outcome, developments.summary, developments.pull_request)
            IS DISTINCT FROM (EXCLUDED.status, EXCLUDED.stage, EXCLUDED.question, EXCLUDED.questions, EXCLUDED.outcome, EXCLUDED.summary, EXCLUDED.pull_request)
"""


class PostgresTaskRepository(TaskRepository):
    """One row per development in the team database; a task is the rows of its key."""

    def __init__(self, uri: str):
        self.uri = uri

    def setup(self):
        """Create the table and its indexes if they do not exist."""
        create_schema(self.uri, SCHEMA)

    def get(self, key):
        rows = self._fetch_all(f"SELECT {COLUMNS} FROM developments WHERE task_key = %s ORDER BY created_at", (key,))
        return Task(key, [to_development(row) for row in rows])

    def save(self, task):
        try:
            with connect(self.uri) as connection:
                for development in task.developments:
                    connection.execute(UPSERT, as_row(development))
        except UniqueViolation as error:
            raise self._conflict(task, error.diag.constraint_name) from error

    def all(self):
        tasks: dict[str, Task] = {}
        for row in self._fetch_all(f"SELECT {COLUMNS} FROM developments ORDER BY created_at"):
            tasks.setdefault(row["task_key"], Task(row["task_key"])).developments.append(to_development(row))
        return list(tasks.values())

    def open_development_on(self, machine):
        rows = self._fetch_all(
            f"SELECT {COLUMNS} FROM developments WHERE machine = %s AND status IN ('running', 'waiting', 'stopped')",
            (machine,),
        )
        return to_development(rows[0]) if rows else None

    def development(self, development_id):
        rows = self._fetch_all(f"SELECT {COLUMNS} FROM developments WHERE id = %s", (development_id,))
        return to_development(rows[0]) if rows else None

    def _conflict(self, task, index):
        """The domain error for a unique index that another development got first."""
        if index == ONE_OPEN_DEVELOPMENT_PER_MACHINE:
            busy = self.open_development_on(task.current_development().machine)
            return MachineBusy(busy.task_key if busy else task.key)
        return TaskInProgress(task.key)

    def _fetch_all(self, query, params=()):
        with connect(self.uri) as connection:
            return connection.execute(query, params).fetchall()


def as_row(development: Development) -> dict:
    return {
        "id": development.id,
        "task_key": development.task_key,
        "machine": development.machine,
        "status": development.status.value,
        "stage": development.stage.value if development.stage else None,
        "question": development.question,
        "questions": Jsonb(development.questions),
        "outcome": development.outcome,
        "summary": development.summary,
        "pull_request": development.pull_request,
    }


def to_development(row: dict) -> Development:
    return Development(
        id=row["id"],
        task_key=row["task_key"],
        machine=row["machine"],
        status=Status(row["status"]),
        stage=Stage(row["stage"]) if row["stage"] else None,
        question=row["question"],
        questions=row["questions"],
        outcome=row["outcome"],
        summary=row["summary"],
        pull_request=row["pull_request"],
    )
