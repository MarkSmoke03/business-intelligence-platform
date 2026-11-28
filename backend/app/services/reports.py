"""Downloadable CSV reports, built from the same services as the screens so numbers match.

Formatting choices:
- Amounts are plain decimals (1234.56) so spreadsheets treat them as numbers.
- A UTF-8 byte-order mark is written first so Excel shows characters like "—" correctly.
- Text cells starting with = + - @ (or tab/CR) are prefixed with an apostrophe. Imported text
  could otherwise run as a spreadsheet formula when the file is opened ("CSV injection").
"""

import csv
import io
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.metrics import ageing_bucket, invoice_age_days
from app.domain.periods import ReportingPeriod
from app.models import Expense, Invoice
from app.services.analytics import dashboard, finance, inventory
from app.services.analytics import queries as q
from app.services.analytics.customers import build_customers

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
Row = list[object]


def safe_cell(value: object) -> object:
    """Neutralise text that a spreadsheet would execute. Numbers pass through unchanged."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    return value


def to_csv(header: Row, rows: Iterable[Row]) -> str:
    buffer = io.StringIO()
    buffer.write("﻿")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return buffer.getvalue()


@dataclass(frozen=True)
class ReportContext:
    session: Session
    business_id: uuid.UUID
    period: ReportingPeriod
    preset: str | None
    today: date


@dataclass(frozen=True)
class ReportSpec:
    key: str
    title: str
    description: str
    uses_period: bool
    build: Callable[[ReportContext], str]


def _management_summary(ctx: ReportContext) -> str:
    kpis = dashboard.build_kpis(ctx.session, ctx.business_id, ctx.period, ctx.preset, ctx.today)
    cur, prev = ctx.period.current, ctx.period.previous
    rows: list[Row] = [
        [k.label, k.value, k.previous_value, k.change_pct, k.context] for k in kpis.kpis
    ]
    return to_csv(
        ["Metric", f"{cur.start} to {cur.end}", f"{prev.start} to {prev.end}", "Change %", "Note"],
        rows,
    )


def _profit_and_loss(ctx: ReportContext) -> str:
    f = finance.build_finance_overview(ctx.session, ctx.business_id, ctx.period, ctx.preset)
    rows: list[Row] = [
        [
            r.start,
            r.end,
            "yes" if r.is_partial else "no",
            r.revenue,
            r.cost_of_goods_sold,
            r.gross_profit,
            r.operating_expenses,
            r.net_profit,
            r.net_margin_pct,
        ]
        for r in [*f.profit_and_loss, f.profit_and_loss_total]
    ]
    rows[-1][0], rows[-1][1] = "TOTAL", ""
    return to_csv(
        [
            "Month start",
            "Month end",
            "Partial month",
            "Revenue",
            "Cost of goods sold",
            "Gross profit",
            "Operating expenses",
            "Net profit",
            "Net margin %",
        ],
        rows,
    )


def _aged_receivables(ctx: ReportContext) -> str:
    open_invoices = q.open_invoices(ctx.session, ctx.business_id, ctx.today)
    numbers = dict(
        ctx.session.execute(
            select(Invoice.id, Invoice.invoice_number).where(
                Invoice.id.in_([i.invoice_id for i in open_invoices])
            )
        ).all()
    )
    rows: list[Row] = []
    for inv in sorted(open_invoices, key=lambda i: (i.customer_name, i.issue_date)):
        age = invoice_age_days(inv.issue_date, ctx.today)
        rows.append(
            [
                numbers.get(inv.invoice_id),
                inv.customer_name,
                inv.issue_date,
                inv.due_date,
                inv.total_amount,
                inv.amount_paid,
                inv.outstanding,
                age,
                ageing_bucket(age).value,
                max((ctx.today - inv.due_date).days, 0),
            ]
        )
    return to_csv(
        [
            "Invoice",
            "Customer",
            "Issued",
            "Due",
            "Total",
            "Paid",
            "Outstanding",
            "Age (days)",
            "Ageing bucket",
            "Days overdue",
        ],
        rows,
    )


def _customer_balances(ctx: ReportContext) -> str:
    data = build_customers(ctx.session, ctx.business_id, ctx.period, ctx.preset, ctx.today)
    return to_csv(
        [
            "Code",
            "Customer",
            "Type",
            "City",
            "Revenue (period)",
            "Orders (period)",
            "Outstanding",
            "Overdue",
            "Credit limit",
            "Credit used %",
            "Avg days to pay",
            "Last order",
        ],
        [
            [
                c.code,
                c.name,
                c.customer_type.value,
                c.city,
                c.revenue,
                c.orders,
                c.outstanding,
                c.overdue,
                c.credit_limit,
                c.credit_used_pct,
                c.average_days_to_pay,
                c.last_order_date,
            ]
            for c in data.customers
        ],
    )


def _stock_valuation(ctx: ReportContext) -> str:
    data = inventory.build_inventory_overview(
        ctx.session, ctx.business_id, ctx.period, ctx.preset, ctx.today
    )
    rows: list[Row] = [
        [
            r.sku,
            r.name,
            r.category,
            r.unit_of_measure,
            r.quantity_on_hand,
            r.reorder_level,
            r.unit_cost,
            r.value,
            r.avg_daily_units_sold,
            r.days_of_cover,
            r.on_order_quantity,
            r.status.value,
        ]
        for r in data.stock
    ]
    rows.append(["TOTAL", "", "", "", "", "", "", data.total_value, "", "", "", ""])
    return to_csv(
        [
            "SKU",
            "Product",
            "Category",
            "Unit",
            "On hand",
            "Reorder level",
            "Unit cost",
            "Value at cost",
            "Sold per day (30d)",
            "Days of cover",
            "On order",
            "Status",
        ],
        rows,
    )


def _sales_by_product(ctx: ReportContext) -> str:
    data = dashboard.build_top_products(ctx.session, ctx.business_id, ctx.period, ctx.preset, 1000)
    return to_csv(
        [
            "SKU",
            "Product",
            "Category",
            "Units sold",
            "Revenue",
            "Previous revenue",
            "Change %",
            "Gross margin %",
            "Share %",
            "Stock status",
        ],
        [
            [
                p.sku,
                p.name,
                p.category,
                p.units_sold,
                p.revenue,
                p.previous_revenue,
                p.change_pct,
                p.gross_margin_pct,
                p.share_pct,
                p.stock_status.value,
            ]
            for p in data.products
        ],
    )


def _expense_register(ctx: ReportContext) -> str:
    span = ctx.period.current
    rows = ctx.session.scalars(
        select(Expense)
        .where(
            Expense.business_id == ctx.business_id,
            Expense.expense_date.between(span.start, span.end),
        )
        .order_by(Expense.expense_date, Expense.category)
    ).all()
    return to_csv(
        ["Date", "Category", "Description", "Amount", "Payment method", "Reference", "Source"],
        [
            [
                e.expense_date,
                e.category.value,
                e.description,
                e.amount,
                e.payment_method.value if e.payment_method else "",
                e.reference,
                "import" if e.data_import_id else "recorded",
            ]
            for e in rows
        ],
    )


REPORTS: dict[str, ReportSpec] = {
    spec.key: spec
    for spec in (
        ReportSpec(
            "management-summary",
            "Management summary",
            "The six headline KPIs for the period against the previous period, with notes.",
            True,
            _management_summary,
        ),
        ReportSpec(
            "profit-and-loss",
            "Profit and loss",
            "Monthly revenue, cost of goods sold, expenses, net profit and margin.",
            True,
            _profit_and_loss,
        ),
        ReportSpec(
            "aged-receivables",
            "Aged receivables",
            "Every unpaid invoice today with its age, ageing bucket and days overdue.",
            False,
            _aged_receivables,
        ),
        ReportSpec(
            "customer-balances",
            "Customer balances",
            "Each customer's revenue for the period, balances, credit use and payment speed.",
            True,
            _customer_balances,
        ),
        ReportSpec(
            "stock-valuation",
            "Stock valuation",
            "Stock on hand for every SKU valued at cost, with days of cover and status.",
            False,
            _stock_valuation,
        ),
        ReportSpec(
            "sales-by-product",
            "Sales by product",
            "Units, revenue, margin and change for every product sold in the period.",
            True,
            _sales_by_product,
        ),
        ReportSpec(
            "expense-register",
            "Expense register",
            "Every operating expense in the period, marking those that came from imports.",
            True,
            _expense_register,
        ),
    )
}


def render(key: str, ctx: ReportContext) -> tuple[str, str]:
    """Return (filename, csv text) for a report key."""
    spec = REPORTS.get(key)
    if spec is None:
        raise NotFoundError("Report not found.")
    span = ctx.period.current
    suffix = f"{span.start}_to_{span.end}" if spec.uses_period else f"as_of_{ctx.today}"
    return f"ledgerlens-{key}-{suffix}.csv", spec.build(ctx)
