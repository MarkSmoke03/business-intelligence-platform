import pytest
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.db.diagnostics import describe


def error(cls: type, message: str) -> OperationalError:
    return cls("SELECT 1", {}, Exception(message))


@pytest.mark.parametrize(
    ("cls", "message", "code"),
    [
        # Exactly what a Windows user saw when a locally installed PostgreSQL owned the port.
        (
            OperationalError,
            'connection failed: FATAL:  password authentication failed for user "ledgerlens"',
            "database_login_rejected",
        ),
        (OperationalError, 'FATAL:  role "ledgerlens" does not exist', "database_login_rejected"),
        (OperationalError, 'FATAL:  database "ledgerlens" does not exist', "database_missing"),
        (
            OperationalError,
            "connection refused. Is the server running on that host?",
            "database_unavailable",
        ),
        (OperationalError, "timeout expired", "database_unavailable"),
        (ProgrammingError, 'relation "users" does not exist', "database_not_migrated"),
    ],
)
def test_classification(cls: type, message: str, code: str) -> None:
    problem = describe(error(cls, message))
    assert problem.code == code
    assert "ledgerlens:ledgerlens" not in problem.message  # never leak credentials


def test_login_rejected_message_names_the_cause_and_the_fix() -> None:
    problem = describe(error(OperationalError, "password authentication failed for user"))
    assert "Another PostgreSQL" in problem.message
    assert "START_HERE.txt" in problem.message
