import uuid
from datetime import date
from decimal import Decimal

from app.domain.metrics import AgeingBucket
from app.domain.receivables import OpenInvoice, summarise_receivables

AS_OF = date(2026, 3, 31)
ALPHA, BETA = uuid.uuid4(), uuid.uuid4()


def invoice(
    customer: uuid.UUID, name: str, issued: date, due: date, total: str, paid: str
) -> OpenInvoice:
    return OpenInvoice(uuid.uuid4(), customer, name, issued, due, Decimal(total), Decimal(paid))


def test_summary_splits_current_overdue_and_ages_by_issue_date() -> None:
    invoices = [
        invoice(
            ALPHA, "Alpha", date(2026, 3, 5), date(2026, 4, 4), "410.00", "100.00"
        ),  # current, 26d
        invoice(
            ALPHA, "Alpha", date(2026, 2, 10), date(2026, 3, 12), "390.00", "90.00"
        ),  # overdue, 49d
        invoice(
            BETA, "Beta", date(2025, 12, 1), date(2025, 12, 31), "200.00", "0"
        ),  # overdue, 120d
        invoice(BETA, "Beta", date(2026, 3, 20), date(2026, 3, 20), "60.00", "60.00"),  # fully paid
    ]
    s = summarise_receivables(invoices, AS_OF)

    assert s.total_outstanding == Decimal("810.00")
    assert (s.current_amount, s.current_count) == (Decimal("310.00"), 1)
    assert (s.overdue_amount, s.overdue_count) == (Decimal("500.00"), 2)
    assert s.buckets[AgeingBucket.DAYS_0_30].amount == Decimal("310.00")
    assert s.buckets[AgeingBucket.DAYS_31_60].amount == Decimal("300.00")
    assert s.buckets[AgeingBucket.DAYS_61_90].amount == Decimal("0")
    assert s.buckets[AgeingBucket.DAYS_90_PLUS].amount == Decimal("200.00")
    assert sum(b.amount for b in s.buckets.values()) == s.total_outstanding


def test_customers_sorted_by_overdue_balance() -> None:
    invoices = [
        invoice(ALPHA, "Alpha", date(2026, 1, 1), date(2026, 1, 31), "100.00", "0"),
        invoice(BETA, "Beta", date(2026, 1, 1), date(2026, 1, 31), "900.00", "0"),
        invoice(BETA, "Beta", date(2026, 3, 30), date(2026, 4, 29), "50.00", "0"),
    ]
    s = summarise_receivables(invoices, AS_OF)
    beta = s.customers[0]
    assert beta.customer_name == "Beta"
    assert (beta.overdue, beta.outstanding, beta.open_invoice_count) == (
        Decimal("900.00"),
        Decimal("950.00"),
        2,
    )
    assert beta.oldest_invoice_age_days == 89


def test_overpayment_is_not_negative_receivable() -> None:
    s = summarise_receivables([invoice(ALPHA, "Alpha", AS_OF, AS_OF, "100", "120")], AS_OF)
    assert s.total_outstanding == Decimal("0.00")
    assert s.customers == []


def test_empty() -> None:
    s = summarise_receivables([], AS_OF)
    assert s.total_outstanding == Decimal("0.00")
    assert all(b.invoice_count == 0 for b in s.buckets.values())
