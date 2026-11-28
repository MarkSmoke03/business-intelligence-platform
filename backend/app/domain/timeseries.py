"""Bucketing a daily series into daily/weekly/monthly points aligned with a comparison period."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from app.domain.periods import DateRange


class Granularity(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


@dataclass(frozen=True)
class Bucket:
    current: DateRange
    previous: DateRange
    is_partial: bool = False  # shorter than a full week / calendar month


def _month_end(day: date) -> date:
    next_month = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return next_month - timedelta(days=1)


def build_buckets(period: DateRange, granularity: Granularity) -> list[Bucket]:
    """Split `period` into consecutive buckets and pair each with a comparison range.

    - daily:   one bucket per day
    - weekly:  7-day chunks counted from the period start (the last may be shorter)
    - monthly: calendar months, clipped to the period (first/last may be partial)

    Each bucket's comparison range is the same dates shifted back by the period length, so
    bucket N of the current period lines up with the equivalent slice of the previous period.
    """
    shift = -period.days
    buckets: list[Bucket] = []
    cursor = period.start
    while cursor <= period.end:
        if granularity is Granularity.DAILY:
            end = cursor
        elif granularity is Granularity.WEEKLY:
            end = min(cursor + timedelta(days=6), period.end)
        else:
            end = min(_month_end(cursor), period.end)
        current = DateRange(cursor, end)
        if granularity is Granularity.WEEKLY:
            partial = current.days < 7
        elif granularity is Granularity.MONTHLY:
            partial = cursor.day != 1 or end != _month_end(cursor)
        else:
            partial = False
        buckets.append(Bucket(current=current, previous=current.shift(shift), is_partial=partial))
        cursor = end + timedelta(days=1)
    return buckets


def sum_range(daily: Mapping[date, Decimal], span: DateRange) -> Decimal:
    total = Decimal("0")
    day = span.start
    while day <= span.end:
        total += daily.get(day, Decimal("0"))
        day += timedelta(days=1)
    return total


def allowed_granularities(period: DateRange) -> list[Granularity]:
    """Granularities that produce a meaningful chart for this period length."""
    options = [Granularity.DAILY]
    if period.days >= 14:
        options.append(Granularity.WEEKLY)
    if period.days >= 60:
        options.append(Granularity.MONTHLY)
    return options


def default_granularity(period: DateRange) -> Granularity:
    if period.days <= 31:
        return Granularity.DAILY
    if period.days <= 120:
        return Granularity.WEEKLY
    return Granularity.MONTHLY
