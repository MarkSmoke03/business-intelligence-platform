import uuid
from typing import Literal

from pydantic import Field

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


class BusinessUpdateIn(ApiModel):
    """Editable business settings (owner only). Currency and time zone are fixed for now:
    changing them would require converting existing amounts and dates."""

    name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, min_length=2, max_length=100)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    date_format: Literal["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"] | None = None
    fiscal_year_start_month: int | None = Field(default=None, ge=1, le=12)
