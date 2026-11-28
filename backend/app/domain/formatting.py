"""Human-readable formatting for generated insight text (KPI context lines, alerts).

The frontend formats numbers it displays itself; these helpers exist only so that
server-generated sentences read naturally, e.g. "Transport up 74% (+K 54.3k)".
"""

from decimal import Decimal


def format_compact_zmw(amount: Decimal | int | float) -> str:
    """K 950, K 12.5k, K 1.25M — sign-aware, using the Zambian Kwacha symbol."""
    value = float(amount)
    sign = "−" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        body = f"{value / 1_000_000:.2f}M"
    elif value >= 1_000:
        body = f"{value / 1_000:.1f}k"
    else:
        body = f"{value:,.0f}"
    return f"{sign}K {body}"


def format_signed_compact_zmw(amount: Decimal | int | float) -> str:
    prefix = "+" if float(amount) > 0 else ""
    return prefix + format_compact_zmw(amount)


def format_pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.1f}%"


def pluralise(count: int, singular: str, plural: str | None = None) -> str:
    word = singular if count == 1 else (plural or f"{singular}s")
    return f"{count} {word}"
