import logging
import time

from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api.deps import DbSession
from app.core.config import get_settings
from app.db.diagnostics import describe as describe_database_problem
from app.schemas.health import DatabaseHealth, HealthOut

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthOut, summary="Service and database health")
def health(session: DbSession, response: Response) -> HealthOut:
    """Returns 200 when the API and database are reachable, 503 when the database is not."""
    settings = get_settings()
    try:
        started = time.perf_counter()
        session.execute(text("SELECT 1"))
        latency = (time.perf_counter() - started) * 1000
        revision = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
        database = DatabaseHealth(
            status="ok", latency_ms=round(latency, 2), migration_revision=revision
        )
    except DBAPIError as exc:
        problem = describe_database_problem(exc)
        logger.warning("Health check: %s", problem.code)
        database = DatabaseHealth(status="unavailable", problem=problem.message)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthOut(
        status="ok" if database.status == "ok" else "degraded",
        version=settings.app_version,
        environment=settings.app_env,
        database=database,
    )
