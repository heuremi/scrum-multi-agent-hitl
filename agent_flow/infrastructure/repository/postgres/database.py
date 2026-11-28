import psycopg
from psycopg.rows import dict_row


def connect(uri: str) -> psycopg.Connection:
    """A connection whose rows are dictionaries."""
    return psycopg.connect(uri, row_factory=dict_row)


def create_schema(uri: str, statements) -> None:
    """Run a repository's CREATE statements; each one must be safe to run again."""
    with connect(uri) as connection:
        for statement in statements:
            connection.execute(statement)
