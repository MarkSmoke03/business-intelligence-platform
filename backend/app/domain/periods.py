"""Reporting periods: resolving presets into date ranges and their comparison periods."""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class PeriodPreset(StrEnum):
    LAST_7_DAYS = "7d"
    LAST_30_DAYS = "30d"
    LAST_90_DAYS = "90d"
    LAST_12_MONTHS = "12m"
    YEAR_TO_DATE = "ytd"


@dataclass(frozen=True)
class DateRange:
    """An inclusive range of calendar dates."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(f"Range end {self.end} is before start {self.start}")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def contains(self, value: date) -> bool:
        return self.start <= value <= self.end

    def shift(self, days: int) -> "DateRange":
        delta = timedelta(days=days)
        return DateRange(self.start + delta, self.end + delta)


@dataclass(frozen=True)
class ReportingPeriod:
    current: DateRange
    previous: DateRange


def resolve_preset(preset: PeriodPreset, today: date) -> DateRange:
    """Turn a preset into a concrete range that ends on `today` (inclusive)."""
    match preset:
        case PeriodPreset.LAST_7_DAYS:
            return DateRange(today - timedelta(days=6), today)
        case PeriodPreset.LAST_30_DAYS:
            return DateRange(today - timedelta(days=29), today)
        case PeriodPreset.LAST_90_DAYS:
            return DateRange(today - timedelta(days=89), today)
        case PeriodPreset.LAST_12_MONTHS:
            return DateRange(today - timedelta(days=364), today)
        case PeriodPreset.YEAR_TO_DATE:
            return DateRange(date(today.year, 1, 1), today)
    raise ValueError(f"Unknown period preset: {preset}")


def previous_period(current: DateRange) -> DateRange:
    """The equally long period immediately before `current`.

    e.g. 1–30 Nov  ->  2–31 Oct. Comparing equal-length periods keeps totals comparable."""
    return current.shift(-current.days)


def build_reporting_period(current: DateRange) -> ReportingPeriod:
    return ReportingPeriod(current=current, previous=previous_period(current))
