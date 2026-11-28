"""Shared FastAPI dependencies."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, Path, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError, UnprocessableError
from app.db.session import get_db
from app.domain.periods import (
    DateRange,
    PeriodPreset,
    ReportingPeriod,
    build_reporting_period,
    resolve_preset,
)
from app.models import Business, User, UserSession
from app.models.enums import UserRole
from app.services import auth as auth_service

DbSession = Annotated[Session, Depends(get_db)]
MAX_RANGE_DAYS = 3 * 366
SESSION_COOKIE = "ll_session"

# auto_error=False: we raise our own 401 with the standard error envelope.
_bearer = HTTPBearer(auto_error=False, description="Session token from POST /auth/login")


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def get_auth(
    request: Request,
    session: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthContext:
    """The signed-in user. The token comes from `Authorization: Bearer …` (server-to-server
    calls from the Next.js server) or the `ll_session` cookie (browser calls that pass through
    the Next.js /api/backend rewrite)."""
    token = credentials.credentials if credentials else request.cookies.get(SESSION_COOKIE)
    if not token:
        raise auth_service.AuthenticationError("Sign in to continue.")
    user, user_session = auth_service.resolve(session, token)
    return AuthContext(user=user, session=user_session)


Auth = Annotated[AuthContext, Depends(get_auth)]


def get_current_user(auth: Auth) -> User:
    return auth.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_business(
    session: DbSession,
    user: CurrentUser,
    business_id: Annotated[uuid.UUID, Path(description="Business ID")],
) -> Business:
    # A user only ever sees their own business. Another business's ID gets the same 404 as a
    # non-existent one, so IDs of other tenants can't be probed.
    if business_id != user.business_id:
        raise NotFoundError("Business not found.")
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


# Who may change data. Viewers are read-only; only owners manage business settings.
WRITE_ROLES = frozenset({UserRole.OWNER, UserRole.MANAGER, UserRole.ANALYST})
ADMIN_ROLES = frozenset({UserRole.OWNER})


def require_roles(allowed: frozenset[UserRole]) -> Callable[[User], User]:
    def check(user: CurrentUser) -> User:
        if user.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return user

    return check


Writer = Annotated[User, Depends(require_roles(WRITE_ROLES))]
Admin = Annotated[User, Depends(require_roles(ADMIN_ROLES))]
