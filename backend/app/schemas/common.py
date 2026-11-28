from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer

# Monetary values are serialised as fixed 2-dp strings ("12345.60") so no precision is
# lost in JSON. Clients convert to numbers only for display/charting.
Money = Annotated[Decimal, PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json")]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DateRangeOut(ApiModel):
    start: date
    end: date
    days: int


class PeriodOut(ApiModel):
    preset: str | None  # None when a custom start/end was supplied
    current: DateRangeOut
    previous: DateRangeOut


class PageMeta(ApiModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class ErrorBody(ApiModel):
    code: str
    message: str
    details: object | None = None


class ErrorResponse(ApiModel):
    error: ErrorBody
