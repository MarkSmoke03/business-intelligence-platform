"""Shared FastAPI dependencies."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, UnprocessableError
from app.db.session import get_db
from app.domain.periods import (
    DateRange,
    PeriodPreset,
    ReportingPeriod,
    build_reporting_period,
    resolve_preset,
)
from app.models import Business, User
from app.models.enums import UserRole

DbSession = Annotated[Session, Depends(get_db)]
MAX_RANGE_DAYS = 3 * 366


def get_business(
    session: DbSession, business_id: Annotated[uuid.UUID, Path(description="Business ID")]
) -> Business:
    business = session.get(Business, business_id)
    if business is None:
        raise NotFoundError("Business not found.")
    return business


CurrentBusiness = Annotated[Business, Depends(get_business)]


def business_today(business: CurrentBusiness) -> date:
    """'Today' in the business's own time zone (Lusaka is UTC+2, so this matters near midnight)."""
    return datetime.now(ZoneInfo(business.timezone)).date()


Today = Annotated[date, Depends(business_today)]


@dataclass(frozen=True)
class PeriodSelection:
    period: ReportingPeriod
    preset: str | None


def get_period(
    today: Today,
    period: Annotated[
        PeriodPreset, Query(description="Preset range ending today. Ignored if dates are given.")
    ] = PeriodPreset.LAST_30_DAYS,
    start_date: Annotated[date | None, Query(description="Custom range start (inclusive)")] = None,
    end_date: Annotated[date | None, Query(description="Custom range end (inclusive)")] = None,
) -> PeriodSelection:
    if (start_date is None) != (end_date is None):
        raise UnprocessableError("Provide both start_date and end_date, or neither.")
    if start_date is not None and end_date is not None:
        if end_date < start_date:
            raise UnprocessableError("end_date must be on or after start_date.")
        if (end_date - start_date) > timedelta(days=MAX_RANGE_DAYS):
            raise UnprocessableError("Date ranges are limited to 3 years.")
        return PeriodSelection(build_reporting_period(DateRange(start_date, end_date)), None)
    return PeriodSelection(build_reporting_period(resolve_preset(period, today)), period.value)


Period = Annotated[PeriodSelection, Depends(get_period)]


def get_demo_user(session: DbSession, business: CurrentBusiness) -> User | None:
    """Stand-in for the authenticated user until authentication is implemented."""
    return session.scalars(
        select(User)
        .where(User.business_id == business.id, User.role == UserRole.OWNER)
        .order_by(User.created_at)
        .limit(1)
    ).first()
