"""Finance page: monthly P&L, cash flow, receivables health and payables.

Cash flow is measured on actual money movements:
  in  = customer payments by payment date
  out = supplier payments by `purchase_orders.paid_date` + operating expenses by expense date
        (expenses are assumed paid when incurred; there is no separate expense-payment record).
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.domain.metrics import ProfitBreakdown, quantize_money
from app.domain.periods import DateRange, ReportingPeriod
from app.domain.timeseries import Granularity, build_buckets, sum_range
from app.models import Expense, Payment, PurchaseOrder, Sale, SaleItem, Supplier
from app.models.enums import ExpenseCategory, PurchaseOrderStatus, SaleStatus
from app.schemas import sections as s
from app.services.analytics import queries as q
from app.services.analytics.dashboard import period_out

ZERO = Decimal("0")


def _daily(
    session: Session,
    day_column: ColumnElement[date],
    amount: ColumnElement[Any],
    filters: list[ColumnElement[bool]],
    *joins: tuple[Any, ColumnElement[bool]],
) -> dict[date, Decimal]:
    stmt = select(day_column, func.sum(amount))
    for target, on in joins:
        stmt = stmt.join(target, on)
    rows = session.execute(stmt.where(*filters).group_by(day_column)).all()
    return {day: total for day, total in rows if day is not None}


def _pnl_row(start: date, end: date, partial: bool, profit: ProfitBreakdown) -> s.ProfitAndLossRow:
    return s.ProfitAndLossRow(
        start=start,
        end=end,
        is_partial=partial,
        revenue=quantize_money(profit.revenue),
        cost_of_goods_sold=quantize_money(profit.cost_of_goods_sold),
        gross_profit=profit.gross_profit,
        operating_expenses=quantize_money(profit.operating_expenses),
        net_profit=profit.net_profit,
        net_margin_pct=profit.net_margin_pct,
    )


def build_payables(session: Session, business_id: uuid.UUID, as_of: date) -> s.PayablesSummary:
    """Supplier balances as at the end of `as_of`.

    Owed   = received on/before as_of and not paid by then.
    Overdue = owed and past the supplier's payment terms.
    Committed = ordered on/before as_of but not yet received (will become payable)."""
    rows = session.execute(
        select(PurchaseOrder, Supplier.name, Supplier.payment_terms_days)
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .where(
            PurchaseOrder.business_id == business_id,
            PurchaseOrder.status != PurchaseOrderStatus.CANCELLED,
            PurchaseOrder.order_date <= as_of,
        )
    ).all()
    outstanding = overdue = committed = ZERO
    unpaid = 0
    per_supplier: dict[uuid.UUID, s.SupplierBalance] = {}
    for po, name, terms in rows:
        received = po.received_date is not None and po.received_date <= as_of
        if not received:
            committed += po.total_amount
            continue
        if po.paid_date is not None and po.paid_date <= as_of:
            continue
        unpaid += 1
        outstanding += po.total_amount
        balance = per_supplier.setdefault(
            po.supplier_id,
            s.SupplierBalance(
                supplier_id=po.supplier_id,
                name=name,
                outstanding=ZERO,
                overdue=ZERO,
                oldest_days=0,
                open_orders=0,
            ),
        )
        balance.outstanding += po.total_amount
        balance.open_orders += 1
        assert po.received_date is not None
        balance.oldest_days = max(balance.oldest_days, (as_of - po.received_date).days)
        if po.received_date + timedelta(days=terms) < as_of:
            overdue += po.total_amount
            balance.overdue += po.total_amount
    suppliers = sorted(
        per_supplier.values(), key=lambda b: (b.overdue, b.outstanding), reverse=True
    )
    return s.PayablesSummary(
        as_of=as_of,
        outstanding=quantize_money(outstanding),
        overdue=quantize_money(overdue),
        unpaid_orders=unpaid,
        committed=quantize_money(committed),
        suppliers=suppliers[:6],
    )


def build_finance_overview(
    session: Session, business_id: uuid.UUID, period: ReportingPeriod, preset: str | None
) -> s.FinanceOverviewOut:
    span = period.current
    completed = [
        Sale.business_id == business_id,
        Sale.status == SaleStatus.COMPLETED,
        Sale.sale_date.between(span.start, span.end),
    ]
    revenue = _daily(session, Sale.sale_date, Sale.total_amount, completed)
    cogs = _daily(
        session,
        Sale.sale_date,
        SaleItem.quantity * SaleItem.unit_cost,
        completed,
        (SaleItem, SaleItem.sale_id == Sale.id),
    )
    expense_rows = session.execute(
        select(Expense.expense_date, Expense.category, func.sum(Expense.amount))
        .where(
            Expense.business_id == business_id, Expense.expense_date.between(span.start, span.end)
        )
        .group_by(Expense.expense_date, Expense.category)
    ).all()
    expenses: dict[date, Decimal] = defaultdict(Decimal)
    expenses_by_category: dict[ExpenseCategory, dict[date, Decimal]] = defaultdict(
        lambda: defaultdict(Decimal)
    )
    for day, category, total in expense_rows:
        expenses[day] += total
        expenses_by_category[category][day] += total

    cash_in = _daily(
        session,
        Payment.payment_date,
        Payment.amount,
        [Payment.business_id == business_id, Payment.payment_date.between(span.start, span.end)],
    )
    supplier_paid = _daily(
        session,
        PurchaseOrder.paid_date,
        PurchaseOrder.total_amount,
        [
            PurchaseOrder.business_id == business_id,
            PurchaseOrder.paid_date.between(span.start, span.end),
        ],
    )

    buckets = build_buckets(span, Granularity.MONTHLY)
    pnl, cash, expense_months = [], [], []
    for b in buckets:
        r = b.current
        profit = ProfitBreakdown(sum_range(revenue, r), sum_range(cogs, r), sum_range(expenses, r))
        pnl.append(_pnl_row(r.start, r.end, b.is_partial, profit))
        paid_in = sum_range(cash_in, r)
        paid_suppliers = sum_range(supplier_paid, r)
        paid_expenses = sum_range(expenses, r)
        cash.append(
            s.CashFlowRow(
                start=r.start,
                end=r.end,
                is_partial=b.is_partial,
                cash_in=quantize_money(paid_in),
                paid_to_suppliers=quantize_money(paid_suppliers),
                paid_expenses=quantize_money(paid_expenses),
                net_cash_flow=quantize_money(paid_in - paid_suppliers - paid_expenses),
            )
        )
        amounts = {
            c: quantize_money(sum_range(expenses_by_category[c], r)) for c in ExpenseCategory
        }
        expense_months.append(
            s.ExpenseMonthRow(
                start=r.start,
                end=r.end,
                is_partial=b.is_partial,
                amounts=amounts,
                total=quantize_money(sum(amounts.values(), ZERO)),
            )
        )

    total = ProfitBreakdown(
        sum(revenue.values(), ZERO), sum(cogs.values(), ZERO), sum(expenses.values(), ZERO)
    )

    as_of = span.end
    open_invoices = q.open_invoices(session, business_id, as_of)
    receivable = quantize_money(sum((i.outstanding for i in open_invoices), ZERO))
    overdue = quantize_money(
        sum((i.outstanding for i in open_invoices if i.due_date < as_of), ZERO)
    )
    recent_revenue, _ = q.revenue_and_orders(
        session, business_id, DateRange(as_of - timedelta(days=89), as_of)
    )
    # DSO: how many days of recent sales are still unpaid (receivables / 90-day revenue × 90).
    dso = round(float(receivable / recent_revenue) * 90, 1) if recent_revenue else None

    return s.FinanceOverviewOut(
        period=period_out(period, preset),
        profit_and_loss=pnl,
        profit_and_loss_total=_pnl_row(span.start, span.end, False, total),
        cash_flow=cash,
        receivables=s.ReceivablesHealth(
            as_of=as_of,
            outstanding=receivable,
            overdue=overdue,
            dso_days=dso,
        ),
        payables=build_payables(session, business_id, as_of),
        expenses_by_month=expense_months,
    )
