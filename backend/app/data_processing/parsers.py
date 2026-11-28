"""Parsers for raw text values found in imported spreadsheets.

Each parser accepts a raw string and returns a typed value or raises ValueError with a
message suitable for showing to a user.
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

_CURRENCY_TOKENS = re.compile(r"^(zmw|zk|k)\s*", re.IGNORECASE)
_INTEGER = re.compile(r"^[+-]?\d+$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Day-first formats reflect Zambian convention; ISO is always accepted.
DATE_FORMATS: dict[str, tuple[str, ...]] = {
    "DD/MM/YYYY": ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"),
    "MM/DD/YYYY": ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y"),
    "YYYY-MM-DD": ("%Y-%m-%d",),
}


def parse_decimal(raw: str, *, max_decimal_places: int = 2) -> Decimal:
    """Parse amounts such as '1,234.50', 'K 1 234.50' or 'ZMW1234'."""
    text = _CURRENCY_TOKENS.sub("", raw.strip()).replace(",", "").replace(" ", "")
    if not text:
        raise ValueError("is empty")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"'{raw}' is not a valid number") from None
    if not value.is_finite():
        raise ValueError(f"'{raw}' is not a valid number")
    exponent = value.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > max_decimal_places:
        raise ValueError(f"'{raw}' has more than {max_decimal_places} decimal places")
    return value


def parse_integer(raw: str) -> int:
    text = raw.strip().replace(",", "")
    if not _INTEGER.match(text):
        raise ValueError(f"'{raw}' is not a whole number")
    return int(text)


def parse_date(raw: str, date_format: str = "DD/MM/YYYY") -> date:
    text = raw.strip()
    for pattern in DATE_FORMATS.get(date_format, DATE_FORMATS["DD/MM/YYYY"]):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    raise ValueError(f"'{raw}' is not a valid date (expected {date_format} or YYYY-MM-DD)")


def is_email(raw: str) -> bool:
    return bool(_EMAIL.match(raw.strip()))


def normalise_choice(raw: str) -> str:
    """'Mobile Money' / 'mobile-money' / ' MOBILE_MONEY ' -> 'mobile_money'."""
    return re.sub(r"[\s\-]+", "_", raw.strip().lower())
