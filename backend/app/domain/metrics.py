"""Pure business calculations used by the analytics services.

Everything here is deterministic and free of I/O so it can be unit-tested exhaustively.
Monetary inputs are Decimals; ratios are returned as floats (they are not money).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

CENT = Decimal("0.01")


def quantize_money(value: Decimal) -> Decimal:
    """Round to 2 decimal places using commercial (half-up) rounding."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def sum_money(values: Iterable[Decimal | None]) -> Decimal:
    return quantize_money(sum((v for v in values if v is not None), Decimal("0")))


def percentage_change(current: Decimal | int, previous: Decimal | int) -> float | None:
    """Percentage change from `previous` to `current`, rounded to one decimal place.

    Returns None when the previous value is zero: the change is mathematically undefined,
    and showing "+100%" or "∞" would be misleading. Uses abs(previous) so that a move from
    -100 to -50 reads as an improvement (+50%), not a decline.
    """
    current_d = Decimal(current)
    previous_d = Decimal(previous)
    if previous_d == 0:
        return None
    change = (current_d - previous_d) / abs(previous_d) * 100
    return float(change.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def safe_ratio(numerator: Decimal | int, denominator: Decimal | int) -> float | None:
    """numerator / denominator as a percentage (1 dp), or None if the denominator is zero."""
    if Decimal(denominator) == 0:
        return None
    value = Decimal(numerator) / Decimal(denominator) * 100
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class ProfitBreakdown:
    revenue: Decimal
    cost_of_goods_sold: Decimal
    operating_expenses: Decimal

    @property
    def gross_profit(self) -> Decimal:
        return quantize_money(self.revenue - self.cost_of_goods_sold)

    @property
    def net_profit(self) -> Decimal:
        return quantize_money(self.revenue - self.cost_of_goods_sold - self.operating_expenses)

    @property
    def gross_margin_pct(self) -> float | None:
        return safe_ratio(self.gross_profit, self.revenue)

    @property
    def net_margin_pct(self) -> float | None:
        return safe_ratio(self.net_profit, self.revenue)


# --- Trend direction & sentiment ---------------------------------------------------------


class Direction(StrEnum):
    UP = "up"
    DOWN = "down"
    FLAT = "flat"


class Sentiment(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class Polarity(StrEnum):
    """Whether an increase in a metric is good for the business."""

    HIGHER_IS_BETTER = "higher_is_better"  # revenue, profit, orders
    LOWER_IS_BETTER = "lower_is_better"  # expenses, receivables
    NEUTRAL = "neutral"  # inventory value: more is not inherently good or bad


FLAT_THRESHOLD_PCT = 0.5  # changes smaller than ±0.5% are treated as "flat"


def classify_change(change_pct: float | None, polarity: Polarity) -> tuple[Direction, Sentiment]:
    if change_pct is None or abs(change_pct) < FLAT_THRESHOLD_PCT:
        return Direction.FLAT, Sentiment.NEUTRAL
    direction = Direction.UP if change_pct > 0 else Direction.DOWN
    if polarity is Polarity.NEUTRAL:
        return direction, Sentiment.NEUTRAL
    is_good = (direction is Direction.UP) == (polarity is Polarity.HIGHER_IS_BETTER)
    return direction, Sentiment.POSITIVE if is_good else Sentiment.NEGATIVE


# --- Receivables ageing ------------------------------------------------------------------


class AgeingBucket(StrEnum):
    DAYS_0_30 = "0-30"
    DAYS_31_60 = "31-60"
    DAYS_61_90 = "61-90"
    DAYS_90_PLUS = "90+"


AGEING_BUCKET_ORDER: tuple[AgeingBucket, ...] = tuple(AgeingBucket)


def invoice_age_days(issue_date: date, as_of: date) -> int:
    """Days since the invoice was issued (0 on the issue date)."""
    return max((as_of - issue_date).days, 0)


def ageing_bucket(age_days: int) -> AgeingBucket:
    """Classify an outstanding invoice by its age in days since issue.

    Boundaries are inclusive at the top: 30 -> "0-30", 31 -> "31-60", 90 -> "61-90", 91 -> "90+".
    """
    if age_days < 0:
        raise ValueError("Invoice age cannot be negative")
    if age_days <= 30:
        return AgeingBucket.DAYS_0_30
    if age_days <= 60:
        return AgeingBucket.DAYS_31_60
    if age_days <= 90:
        return AgeingBucket.DAYS_61_90
    return AgeingBucket.DAYS_90_PLUS


def is_overdue(due_date: date, as_of: date, outstanding: Decimal) -> bool:
    return outstanding > 0 and due_date < as_of


# --- Inventory ---------------------------------------------------------------------------


class StockStatus(StrEnum):
    IN_STOCK = "in_stock"
    LOW_STOCK = "low_stock"
    OUT_OF_STOCK = "out_of_stock"


def stock_status(quantity_on_hand: int, reorder_level: int) -> StockStatus:
    """Out of stock at zero; low stock at or below the reorder level."""
    if quantity_on_hand <= 0:
        return StockStatus.OUT_OF_STOCK
    if quantity_on_hand <= reorder_level:
        return StockStatus.LOW_STOCK
    return StockStatus.IN_STOCK


def inventory_value(lines: Iterable[tuple[int, Decimal]]) -> Decimal:
    """Total value of stock given (quantity_on_hand, unit_cost) pairs, valued at cost."""
    return sum_money(Decimal(qty) * cost for qty, cost in lines)


def quantity_at_date(current_quantity: int, received_since: int, sold_since: int) -> int:
    """Reconstruct stock on hand at an earlier date from movements since then.

    on_hand_then = on_hand_now - units received since + units sold since.
    Only valid while receipts and sales are the only stock movements (no manual adjustments).
    """
    return current_quantity - received_since + sold_since
