"""Receivables summary: outstanding balances, overdue amounts and ageing."""

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.domain.metrics import (
    AGEING_BUCKET_ORDER,
    AgeingBucket,
    ageing_bucket,
    invoice_age_days,
    is_overdue,
    quantize_money,
)


@dataclass(frozen=True)
class OpenInvoice:
    invoice_id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    issue_date: date
    due_date: date
    total_amount: Decimal
    amount_paid: Decimal

    @property
    def outstanding(self) -> Decimal:
        return max(self.total_amount - self.amount_paid, Decimal("0"))


@dataclass
class BucketTotal:
    amount: Decimal = Decimal("0")
    invoice_count: int = 0


@dataclass
class CustomerBalance:
    customer_id: uuid.UUID
    customer_name: str
    outstanding: Decimal = Decimal("0")
    overdue: Decimal = Decimal("0")
    oldest_invoice_age_days: int = 0
    open_invoice_count: int = 0


@dataclass
class ReceivablesSummary:
    as_of: date
    total_outstanding: Decimal = Decimal("0")
    current_amount: Decimal = Decimal("0")  # not yet past due date
    current_count: int = 0
    overdue_amount: Decimal = Decimal("0")
    overdue_count: int = 0
    buckets: dict[AgeingBucket, BucketTotal] = field(
        default_factory=lambda: {b: BucketTotal() for b in AGEING_BUCKET_ORDER}
    )
    customers: list[CustomerBalance] = field(default_factory=list)


def summarise_receivables(invoices: list[OpenInvoice], as_of: date) -> ReceivablesSummary:
    """Aggregate open invoices as at `as_of`.

    - "Current" vs "overdue" is decided by the due date.
    - Ageing buckets are by invoice age (days since issue), the common SME convention.
    Fully paid invoices (outstanding == 0) are ignored.
    """
    summary = ReceivablesSummary(as_of=as_of)
    by_customer: dict[uuid.UUID, CustomerBalance] = {}

    for inv in invoices:
        outstanding = inv.outstanding
        if outstanding <= 0:
            continue
        age = invoice_age_days(inv.issue_date, as_of)
        bucket = summary.buckets[ageing_bucket(age)]
        bucket.amount += outstanding
        bucket.invoice_count += 1

        summary.total_outstanding += outstanding
        customer = by_customer.setdefault(
            inv.customer_id, CustomerBalance(inv.customer_id, inv.customer_name)
        )
        customer.outstanding += outstanding
        customer.open_invoice_count += 1
        customer.oldest_invoice_age_days = max(customer.oldest_invoice_age_days, age)

        if is_overdue(inv.due_date, as_of, outstanding):
            summary.overdue_amount += outstanding
            summary.overdue_count += 1
            customer.overdue += outstanding
        else:
            summary.current_amount += outstanding
            summary.current_count += 1

    summary.total_outstanding = quantize_money(summary.total_outstanding)
    summary.overdue_amount = quantize_money(summary.overdue_amount)
    summary.current_amount = quantize_money(summary.current_amount)
    for bucket in summary.buckets.values():
        bucket.amount = quantize_money(bucket.amount)
    summary.customers = sorted(
        by_customer.values(), key=lambda c: (c.overdue, c.outstanding), reverse=True
    )
    return summary
