from typing import Literal

from app.schemas.common import ApiModel


class DatabaseHealth(ApiModel):
    status: Literal["ok", "unavailable"]
    latency_ms: float | None = None
    migration_revision: str | None = None
    problem: str | None = None  # what is wrong and what to do, when unavailable


class HealthOut(ApiModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: DatabaseHealth
