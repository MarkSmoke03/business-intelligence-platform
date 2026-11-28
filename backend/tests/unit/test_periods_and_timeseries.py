from datetime import date
from decimal import Decimal

import pytest

from app.domain.periods import DateRange, PeriodPreset, previous_period, resolve_preset
from app.domain.timeseries import (
    Granularity,
    allowed_granularities,
    build_buckets,
    default_granularity,
    sum_range,
)

TODAY = date(2026, 11, 27)


class TestPeriods:
    @pytest.mark.parametrize(
        ("preset", "start", "days"),
        [
            (PeriodPreset.LAST_7_DAYS, date(2026, 11, 21), 7),
            (PeriodPreset.LAST_30_DAYS, date(2026, 10, 29), 30),
            (PeriodPreset.LAST_90_DAYS, date(2026, 8, 30), 90),
            (PeriodPreset.LAST_12_MONTHS, date(2025, 11, 28), 365),
            (PeriodPreset.YEAR_TO_DATE, date(2026, 1, 1), 331),
        ],
    )
    def test_presets_end_today(self, preset: PeriodPreset, start: date, days: int) -> None:
        span = resolve_preset(preset, TODAY)
        assert (span.start, span.end, span.days) == (start, TODAY, days)

    def test_previous_period_is_equal_length_and_adjacent(self) -> None:
        current = DateRange(date(2026, 3, 1), date(2026, 3, 31))
        prev = previous_period(current)
        assert prev == DateRange(date(2026, 1, 29), date(2026, 2, 28))
        assert prev.days == current.days

    def test_invalid_range_rejected(self) -> None:
        with pytest.raises(ValueError):
            DateRange(date(2026, 3, 2), date(2026, 3, 1))


class TestBuckets:
    period = DateRange(date(2026, 3, 1), date(2026, 3, 31))

    def test_daily(self) -> None:
        buckets = build_buckets(self.period, Granularity.DAILY)
        assert len(buckets) == 31
        assert buckets[0].current == DateRange(date(2026, 3, 1), date(2026, 3, 1))
        assert buckets[0].previous == DateRange(date(2026, 1, 29), date(2026, 1, 29))

    def test_weekly_chunks_from_period_start_with_short_tail(self) -> None:
        buckets = build_buckets(self.period, Granularity.WEEKLY)
        assert [b.current.days for b in buckets] == [7, 7, 7, 7, 3]
        assert buckets[-1].current.end == self.period.end

    def test_monthly_uses_calendar_months_clipped_to_period(self) -> None:
        span = DateRange(date(2026, 1, 15), date(2026, 3, 10))
        buckets = build_buckets(span, Granularity.MONTHLY)
        assert [(b.current.start, b.current.end) for b in buckets] == [
            (date(2026, 1, 15), date(2026, 1, 31)),
            (date(2026, 2, 1), date(2026, 2, 28)),
            (date(2026, 3, 1), date(2026, 3, 10)),
        ]
        assert [b.is_partial for b in buckets] == [True, False, True]

    def test_weekly_tail_is_flagged_partial(self) -> None:
        flags = [b.is_partial for b in build_buckets(self.period, Granularity.WEEKLY)]
        assert flags == [False, False, False, False, True]

    @pytest.mark.parametrize("granularity", list(Granularity))
    def test_buckets_cover_period_exactly(self, granularity: Granularity) -> None:
        buckets = build_buckets(self.period, granularity)
        assert sum(b.current.days for b in buckets) == self.period.days
        for a, b in zip(buckets, buckets[1:], strict=False):
            assert (b.current.start - a.current.end).days == 1
        # Each comparison bucket is the same slice shifted back one full period.
        assert all((b.current.start - b.previous.start).days == self.period.days for b in buckets)

    def test_sum_range_treats_missing_days_as_zero(self) -> None:
        daily = {date(2026, 3, 1): Decimal("10.50"), date(2026, 3, 3): Decimal("4.50")}
        assert sum_range(daily, DateRange(date(2026, 3, 1), date(2026, 3, 3))) == Decimal("15.00")

    def test_granularity_options_depend_on_length(self) -> None:
        week = DateRange(date(2026, 3, 1), date(2026, 3, 7))
        quarter = DateRange(date(2026, 1, 1), date(2026, 3, 31))
        assert allowed_granularities(week) == [Granularity.DAILY]
        assert allowed_granularities(self.period) == [Granularity.DAILY, Granularity.WEEKLY]
        assert Granularity.MONTHLY in allowed_granularities(quarter)
        assert default_granularity(self.period) is Granularity.DAILY
        assert default_granularity(quarter) is Granularity.WEEKLY
