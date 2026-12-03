from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from agent_flow.application.ports import SurveyRepository
from agent_flow.domain.survey import (
    Answer,
    Moment,
    Option,
    QuestionType,
    SurveyAlreadyAnswered,
    SurveyFlow,
    SurveyResponse,
)
from agent_flow.infrastructure.repository.postgres.database import connect, create_schema

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS survey_responses (
        session_id  text NOT NULL,   -- id of the development, the planning or the story run
        moment      text NOT NULL,
        flow        text NOT NULL,
        key         text NOT NULL,   -- the task, the sprint number or the story run
        scale       jsonb NOT NULL,  -- labels of the scale the response was given with
        answers     jsonb NOT NULL,  -- [{id, type, text, answer}] in the questionnaire's order; an answer with its
                                     -- own scale adds {scale, scale_start}, and a multiple one {options}
        machine     text NOT NULL,
        created_at  timestamptz NOT NULL,
        PRIMARY KEY (session_id, moment)
    )
    """,
)

COLUMNS = "session_id, moment, flow, key, scale, answers, machine, created_at"

INSERT = f"""
    INSERT INTO survey_responses ({COLUMNS})
    VALUES (%(session_id)s, %(moment)s, %(flow)s, %(key)s, %(scale)s, %(answers)s, %(machine)s, %(created_at)s)
"""


class PostgresSurveyRepository(SurveyRepository):
    """The survey responses in the team database, one row per session and moment."""

    def __init__(self, uri: str):
        self.uri = uri

    def setup(self):
        """Create the table if it does not exist."""
        create_schema(self.uri, SCHEMA)

    def add(self, response):
        try:
            with connect(self.uri) as connection:
                connection.execute(INSERT, as_row(response))
        except UniqueViolation as error:
            raise SurveyAlreadyAnswered(response.session_id, response.moment) from error

    def of_session(self, session_id):
        with connect(self.uri) as connection:
            rows = connection.execute(
                f"SELECT {COLUMNS} FROM survey_responses WHERE session_id = %s ORDER BY created_at", (session_id,)
            ).fetchall()
        return [to_response(row) for row in rows]


def as_row(response: SurveyResponse) -> dict:
    return {
        "session_id": response.session_id,
        "moment": response.moment.value,
        "flow": response.flow.value,
        "key": response.key,
        "scale": Jsonb(list(response.scale)),
        "answers": Jsonb([_as_item(answer) for answer in response.answers]),
        "machine": response.machine,
        "created_at": response.at,
    }


def to_response(row: dict) -> SurveyResponse:
    return SurveyResponse(
        flow=SurveyFlow(row["flow"]),
        session_id=row["session_id"],
        key=row["key"],
        moment=Moment(row["moment"]),
        answers=tuple(_to_answer(item) for item in row["answers"]),
        scale=tuple(row["scale"]),
        machine=row["machine"],
        at=row["created_at"],
    )


def _as_item(answer: Answer) -> dict:
    marked = isinstance(answer.answer, tuple)
    item = {
        "id": answer.id,
        "type": answer.type.value,
        "text": answer.text,
        "answer": list(answer.answer) if marked else answer.answer,
    }
    if answer.scale is not None:
        item["scale"] = list(answer.scale)
        item["scale_start"] = answer.scale_start
    if answer.options:
        item["options"] = [{"id": option.id, "text": option.text} for option in answer.options]
    return item


def _to_answer(item: dict) -> Answer:
    """The rows stored before the answers had their own scale or options do not have those keys."""
    marked = isinstance(item["answer"], list)
    return Answer(
        item["id"],
        QuestionType(item["type"]),
        item["text"],
        tuple(item["answer"]) if marked else item["answer"],
        scale=tuple(item["scale"]) if "scale" in item else None,
        scale_start=item.get("scale_start", 1),
        options=tuple(Option(option["id"], option["text"]) for option in item.get("options", [])),
    )
