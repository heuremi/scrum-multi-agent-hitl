from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from agent_flow.application.ports import SprintRepository
from agent_flow.domain.development import Status
from agent_flow.domain.planning import Planning
from agent_flow.domain.sprint import PlanningInProgress, Sprint, SprintAlreadyPlanned
from agent_flow.infrastructure.repository.postgres.database import connect, create_schema

ONE_PLANNING_PER_SPRINT = "one_planning_per_sprint"

# The open statuses are the ones in domain.development.OPEN; 'completed' is domain.outcomes.COMPLETED.
SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS sprints (
        number      integer PRIMARY KEY,
        tracker_id  text,  -- the sprint's id in the tracker, once published
        created_at  timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sprint_tasks (
        task_key       text PRIMARY KEY,  -- the key the implementation develops (developments.task_key)
        sprint_number  integer NOT NULL REFERENCES sprints (number),
        story_key      text NOT NULL,
        position       integer NOT NULL   -- order in which the task was published in its sprint
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS plannings (
        id             text PRIMARY KEY,  -- the LangGraph adapter uses it as thread_id
        sprint_number  integer NOT NULL REFERENCES sprints (number),
        machine        text NOT NULL,
        status         text NOT NULL,
        question       text,
        outcome        text,
        summary        text,
        capacity       integer NOT NULL,
        weeks          integer NOT NULL,
        created_at     timestamptz NOT NULL DEFAULT now(),
        updated_at     timestamptz NOT NULL DEFAULT now()
    )
    """,
    "ALTER TABLE plannings ADD COLUMN IF NOT EXISTS questions jsonb NOT NULL DEFAULT '[]'",
    f"""
    CREATE UNIQUE INDEX IF NOT EXISTS {ONE_PLANNING_PER_SPRINT} ON plannings (sprint_number)
        WHERE status IN ('running', 'waiting', 'stopped') OR outcome = 'completed'
    """,
)

PLANNING_COLUMNS = "id, sprint_number, machine, status, question, questions, outcome, summary, capacity, weeks"

UPSERT_SPRINT = """
    INSERT INTO sprints (number, tracker_id) VALUES (%(number)s, %(tracker_id)s)
    ON CONFLICT (number) DO UPDATE SET tracker_id = EXCLUDED.tracker_id
"""

INSERT_TASK = """
    INSERT INTO sprint_tasks (task_key, sprint_number, story_key, position)
    VALUES (%(task_key)s, %(sprint_number)s, %(story_key)s, %(position)s)
    ON CONFLICT (task_key) DO NOTHING
"""

UPSERT_PLANNING = f"""
    INSERT INTO plannings ({PLANNING_COLUMNS})
    VALUES (%(id)s, %(sprint_number)s, %(machine)s, %(status)s, %(question)s, %(questions)s, %(outcome)s,
            %(summary)s, %(capacity)s, %(weeks)s)
    ON CONFLICT (id) DO UPDATE
        SET status = EXCLUDED.status,
            question = EXCLUDED.question,
            questions = EXCLUDED.questions,
            outcome = EXCLUDED.outcome,
            summary = EXCLUDED.summary,
            updated_at = now()
        WHERE (plannings.status, plannings.question, plannings.questions, plannings.outcome, plannings.summary)
            IS DISTINCT FROM (EXCLUDED.status, EXCLUDED.question, EXCLUDED.questions, EXCLUDED.outcome, EXCLUDED.summary)
"""


class PostgresSprintRepository(SprintRepository):
    """The sprints, the keys of their tasks and their plannings, in the team database."""

    def __init__(self, uri: str):
        self.uri = uri

    def setup(self):
        """Create the tables and the index if they do not exist."""
        create_schema(self.uri, SCHEMA)

    def current(self):
        with connect(self.uri) as connection:
            row = connection.execute("SELECT max(number) AS number FROM sprints").fetchone()
            return None if row["number"] is None else self._load(connection, row["number"])

    def get(self, number):
        with connect(self.uri) as connection:
            return self._load(connection, number)

    def save(self, sprint):
        try:
            with connect(self.uri) as connection:
                connection.execute(UPSERT_SPRINT, {"number": sprint.number, "tracker_id": sprint.tracker_id})
                for row in task_rows(sprint):
                    connection.execute(INSERT_TASK, row)
                for planning in sprint.plannings:
                    connection.execute(UPSERT_PLANNING, as_row(planning))
        except UniqueViolation as error:
            if error.diag.constraint_name != ONE_PLANNING_PER_SPRINT:
                raise
            raise self._conflict(sprint.number) from error

    def open_planning_on(self, machine):
        with connect(self.uri) as connection:
            row = connection.execute(
                f"SELECT {PLANNING_COLUMNS} FROM plannings WHERE machine = %s AND status IN ('running', 'waiting', 'stopped')",
                (machine,),
            ).fetchone()
        return to_planning(row) if row else None

    def planning(self, planning_id):
        with connect(self.uri) as connection:
            row = connection.execute(f"SELECT {PLANNING_COLUMNS} FROM plannings WHERE id = %s", (planning_id,)).fetchone()
        return to_planning(row) if row else None

    def _load(self, connection, number):
        row = connection.execute("SELECT number, tracker_id FROM sprints WHERE number = %s", (number,)).fetchone()
        if row is None:
            return None
        sprint = Sprint(row["number"], row["tracker_id"])
        tasks = connection.execute(
            "SELECT task_key, story_key FROM sprint_tasks WHERE sprint_number = %s ORDER BY position", (number,)
        ).fetchall()
        for task in tasks:
            sprint.add_task(task["story_key"], task["task_key"])
        plannings = connection.execute(
            f"SELECT {PLANNING_COLUMNS} FROM plannings WHERE sprint_number = %s ORDER BY created_at", (number,)
        ).fetchall()
        sprint.plannings = [to_planning(planning) for planning in plannings]
        return sprint

    def _conflict(self, number):
        """The domain error for the planning that got to the sprint first."""
        with connect(self.uri) as connection:
            completed = connection.execute(
                "SELECT 1 FROM plannings WHERE sprint_number = %s AND outcome = 'completed'", (number,)
            ).fetchone()
        return SprintAlreadyPlanned(number) if completed else PlanningInProgress(number)


def task_rows(sprint: Sprint) -> list[dict]:
    """One row per task, numbered in the order they were published."""
    tasks = [(story, task) for story, keys in sprint.sprint_backlog.items() for task in keys]
    return [
        {"task_key": task, "sprint_number": sprint.number, "story_key": story, "position": position}
        for position, (story, task) in enumerate(tasks)
    ]


def as_row(planning: Planning) -> dict:
    return {
        "id": planning.id,
        "sprint_number": planning.sprint_number,
        "machine": planning.machine,
        "status": planning.status.value,
        "question": planning.question,
        "questions": Jsonb(planning.questions),
        "outcome": planning.outcome,
        "summary": planning.summary,
        "capacity": planning.capacity,
        "weeks": planning.weeks,
    }


def to_planning(row: dict) -> Planning:
    return Planning(
        id=row["id"],
        sprint_number=row["sprint_number"],
        machine=row["machine"],
        capacity=row["capacity"],
        weeks=row["weeks"],
        status=Status(row["status"]),
        question=row["question"],
        questions=row["questions"],
        outcome=row["outcome"],
        summary=row["summary"],
    )
