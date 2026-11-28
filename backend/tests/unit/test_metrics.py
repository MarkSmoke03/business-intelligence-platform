from datetime import date
from decimal import Decimal

import pytest

from app.domain.metrics import (
    AgeingBucket,
    Direction,
    Polarity,
    ProfitBreakdown,
    Sentiment,
    StockStatus,
    ageing_bucket,
    classify_change,
    inventory_value,
    invoice_age_days,
    is_overdue,
    percentage_change,
    quantity_at_date,
    quantize_money,
    safe_ratio,
    stock_status,
    sum_money,
)

D = Decimal


class TestPercentageChange:
    @pytest.mark.parametrize(
        ("current", "previous", "expected"),
        [
            (D("110"), D("100"), 10.0),
            (D("90"), D("100"), -10.0),
            (D("100"), D("100"), 0.0),
            (D("470"), D("390"), 20.5),  # 20.5128... rounds half-up to 1 dp
            (D("0"), D("250"), -100.0),
            (D("-50"), D("-100"), 50.0),  # a smaller loss is an improvement
            (D("50"), D("-100"), 150.0),  # loss to profit
        ],
    )
    def test_values(self, current: Decimal, previous: Decimal, expected: float) -> None:
        assert percentage_change(current, previous) == expected

    def test_undefined_when_previous_is_zero(self) -> None:
        assert percentage_change(D("500"), D("0")) is None
        assert percentage_change(0, 0) is None

    def test_accepts_integers(self) -> None:
        assert percentage_change(2, 1) == 100.0


class TestClassifyChange:
    def test_revenue_up_is_positive(self) -> None:
        assert classify_change(12.0, Polarity.HIGHER_IS_BETTER) == (
            Direction.UP,
            Sentiment.POSITIVE,
        )

    def test_expenses_up_is_negative(self) -> None:
        assert classify_change(12.0, Polarity.LOWER_IS_BETTER) == (Direction.UP, Sentiment.NEGATIVE)

    def test_expenses_down_is_positive(self) -> None:
        assert classify_change(-3.0, Polarity.LOWER_IS_BETTER) == (
            Direction.DOWN,
            Sentiment.POSITIVE,
        )

    def test_neutral_metric_keeps_direction(self) -> None:
        assert classify_change(-66.1, Polarity.NEUTRAL) == (Direction.DOWN, Sentiment.NEUTRAL)

    @pytest.mark.parametrize("change", [None, 0.0, 0.4, -0.4])
    def test_small_or_undefined_changes_are_flat(self, change: float | None) -> None:
        assert classify_change(change, Polarity.HIGHER_IS_BETTER) == (
            Direction.FLAT,
            Sentiment.NEUTRAL,
        )


class TestProfit:
    def test_net_profit_subtracts_cogs_and_operating_expenses(self) -> None:
        p = ProfitBreakdown(
            revenue=D("470.00"), cost_of_goods_sold=D("340.00"), operating_expenses=D("80.00")
        )
        assert p.gross_profit == D("130.00")
        assert p.net_profit == D("50.00")
        assert p.gross_margin_pct == 27.7
        assert p.net_margin_pct == 10.6

    def test_loss(self) -> None:
        p = ProfitBreakdown(D("100"), D("80"), D("45.50"))
        assert p.net_profit == D("-25.50")
        assert p.net_margin_pct == -25.5

    def test_margins_undefined_without_revenue(self) -> None:
        p = ProfitBreakdown(D("0"), D("0"), D("10"))
        assert p.net_profit == D("-10.00")
        assert p.net_margin_pct is None


class TestMoneyHelpers:
    def test_quantize_rounds_half_up(self) -> None:
        assert quantize_money(D("2.345")) == D("2.35")
        assert quantize_money(D("2.344")) == D("2.34")

    def test_sum_money_ignores_none_and_avoids_float_error(self) -> None:
        assert sum_money([D("0.10"), D("0.20"), None]) == D("0.30")

    def test_safe_ratio(self) -> None:
        assert safe_ratio(D("1"), D("3")) == 33.3
        assert safe_ratio(D("1"), D("0")) is None


class TestReceivablesAgeing:
    @pytest.mark.parametrize(
        ("age", "bucket"),
        [
            (0, AgeingBucket.DAYS_0_30),
            (30, AgeingBucket.DAYS_0_30),
            (31, AgeingBucket.DAYS_31_60),
            (60, AgeingBucket.DAYS_31_60),
            (61, AgeingBucket.DAYS_61_90),
            (90, AgeingBucket.DAYS_61_90),
            (91, AgeingBucket.DAYS_90_PLUS),
            (720, AgeingBucket.DAYS_90_PLUS),
        ],
    )
    def test_bucket_boundaries(self, age: int, bucket: AgeingBucket) -> None:
        assert ageing_bucket(age) is bucket

    def test_negative_age_rejected(self) -> None:
        with pytest.raises(ValueError):
            ageing_bucket(-1)

    def test_invoice_age(self) -> None:
        assert invoice_age_days(date(2026, 3, 1), date(2026, 3, 31)) == 30
        assert invoice_age_days(date(2026, 4, 1), date(2026, 3, 31)) == 0  # future-dated

    def test_overdue_requires_balance_and_past_due_date(self) -> None:
        as_of = date(2026, 3, 31)
        assert is_overdue(date(2026, 3, 30), as_of, D("10"))
        assert not is_overdue(date(2026, 3, 31), as_of, D("10"))  # due today is not overdue
        assert not is_overdue(date(2026, 3, 1), as_of, D("0"))


class TestInventory:
    @pytest.mark.parametrize(
        ("qty", "level", "status"),
        [
            (0, 10, StockStatus.OUT_OF_STOCK),
            (5, 10, StockStatus.LOW_STOCK),
            (10, 10, StockStatus.LOW_STOCK),
            (11, 10, StockStatus.IN_STOCK),
            (0, 0, StockStatus.OUT_OF_STOCK),
        ],
    )
    def test_stock_status(self, qty: int, level: int, status: StockStatus) -> None:
        assert stock_status(qty, level) is status

    def test_inventory_value_at_cost(self) -> None:
        assert inventory_value([(50, D("10.00")), (3, D("100.00")), (0, D("40.00"))]) == D("800.00")
        assert inventory_value([]) == D("0.00")

    def test_quantity_reconstruction(self) -> None:
        # 50 on hand now; since then we received 30 and sold 14 -> there were 34 then.
        assert quantity_at_date(50, received_since=30, sold_since=14) == 34
