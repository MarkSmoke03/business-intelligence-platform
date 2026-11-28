"""Turn low-level database connection errors into messages a person can act on.

The most common local-setup failure is subtle: another PostgreSQL (for example one installed
directly on Windows) answers on the same port as the Docker database, so the API reaches the
wrong server and its login is rejected. A generic "database unavailable" hides that.
"""

from dataclasses import dataclass

from sqlalchemy import make_url
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings

HELP = "See START_HERE.txt → Troubleshooting."


@dataclass(frozen=True)
class DatabaseProblem:
    code: str
    message: str


def _where() -> str:
    url = make_url(get_settings().database_url)
    return f"{url.host or 'localhost'}:{url.port or 5432}"


def describe(exc: DBAPIError) -> DatabaseProblem:
    text = str(exc.orig or exc).lower()
    where = _where()
    if "password authentication failed" in text or ("role" in text and "does not exist" in text):
        return DatabaseProblem(
            "database_login_rejected",
            f"The database at {where} rejected the LedgerLens login. Another PostgreSQL "
            f"(for example one installed on this computer) is probably using that port instead "
            f"of the LedgerLens database. {HELP}",
        )
    if "database" in text and "does not exist" in text:
        return DatabaseProblem(
            "database_missing",
            f"The PostgreSQL server at {where} has no LedgerLens database. {HELP}",
        )
    if "relation" in text and "does not exist" in text:
        return DatabaseProblem(
            "database_not_migrated",
            "The database has no LedgerLens tables yet. Run the migrations "
            "(make migrate, or: alembic upgrade head) and load the demo data (make seed).",
        )
    return DatabaseProblem(
        "database_unavailable",
        f"Can't reach the database at {where}. Is it running? "
        f"(make db-up, or: docker compose up -d db). {HELP}",
    )
