import uuid
from typing import Literal

from app.models.enums import UserRole
from app.schemas.common import ApiModel


class BusinessOut(ApiModel):
    id: uuid.UUID
    name: str
    slug: str
    industry: str
    city: str
    country_code: str
    currency_code: str
    timezone: str
    date_format: str
    fiscal_year_start_month: int


class UserOut(ApiModel):
    id: uuid.UUID
    business_id: uuid.UUID
    email: str
    full_name: str
    job_title: str | None
    role: UserRole


class SessionOut(ApiModel):
    """Who is using the app. Until authentication exists this is a fixed demo user."""

    auth_mode: Literal["demo"]
    user: UserOut
