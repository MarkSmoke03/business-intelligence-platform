"""Aggregate SQL queries for analytics.

Each function answers one well-defined business question for one business and date range.
Totals are computed in PostgreSQL (NUMERIC arithmetic, so results are exact Decimals).
Definitions of every metric are documented in docs/metrics.md.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, Select, and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.domain.periods import DateRange
from app.domain.receivables import OpenInvoice
from app.models import (
    Customer,
    Delivery,
    Expense,
    InventoryItem,
    Invoice,
    Payment,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    Sale,
    SaleItem,
    Supplier,
)
from app.models.enums import (
    DeliveryStatus,
    ExpenseCategory,
    InvoiceStatus,
    PurchaseOrderStatus,
    SaleStatus,
)

ZERO = Decimal("0")


def _completed_sales_in(business_id: uuid.UUID, span: DateRange) -> list[ColumnElement[bool]]:
    return [
        Sale.business_id == business_id,
        Sale.status == SaleStatus.COMPLETED,
        Sale.sale_date.between(span.start, span.end),
    ]


# --- Sales ---------------------------------------------------------------------------------


def revenue_and_orders(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> tuple[Decimal, int]:
    """Revenue = sum of completed sales' totals dated within the range; orders = their count."""
    row = session.execute(
        select(func.coalesce(func.sum(Sale.total_amount), ZERO), func.count(Sale.id)).where(
            *_completed_sales_in(business_id, span)
        )
    ).one()
    return row[0], row[1]


def cost_of_goods_sold(session: Session, business_id: uuid.UUID, span: DateRange) -> Decimal:
    """COGS = Σ quantity × unit cost captured on each sale line at the time of sale."""
    return session.execute(
        select(func.coalesce(func.sum(SaleItem.quantity * SaleItem.unit_cost), ZERO))
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(*_completed_sales_in(business_id, span))
    ).scalar_one()


def revenue_by_category(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> dict[str, Decimal]:
    rows = session.execute(
        select(Product.category, func.sum(SaleItem.line_total))
        .join(Sale, Sale.id == SaleItem.sale_id)
        .join(Product, Product.id == SaleItem.product_id)
        .where(*_completed_sales_in(business_id, span))
        .group_by(Product.category)
    ).all()
    return {category: total for category, total in rows}


def daily_revenue_and_orders(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> dict[date, tuple[Decimal, int]]:
    rows = session.execute(
        select(Sale.sale_date, func.sum(Sale.total_amount), func.count(Sale.id))
        .where(*_completed_sales_in(business_id, span))
        .group_by(Sale.sale_date)
    ).all()
    return {day: (revenue, orders) for day, revenue, orders in rows}


def product_sales(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> dict[uuid.UUID, tuple[int, Decimal, Decimal]]:
    """Per product: (units sold, revenue, cost of goods sold)."""
    rows = session.execute(
        select(
            SaleItem.product_id,
            func.sum(SaleItem.quantity),
            func.sum(SaleItem.line_total),
            func.sum(SaleItem.quantity * SaleItem.unit_cost),
        )
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(*_completed_sales_in(business_id, span))
        .group_by(SaleItem.product_id)
    ).all()
    return {pid: (int(units), revenue, cogs) for pid, units, revenue, cogs in rows}


# --- Expenses ------------------------------------------------------------------------------


def expenses_by_category(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> dict[ExpenseCategory, Decimal]:
    rows = session.execute(
        select(Expense.category, func.sum(Expense.amount))
        .where(
            Expense.business_id == business_id, Expense.expense_date.between(span.start, span.end)
        )
        .group_by(Expense.category)
    ).all()
    totals = {category: ZERO for category in ExpenseCategory}
    totals.update({category: amount for category, amount in rows})
    return totals


# --- Receivables ---------------------------------------------------------------------------


def _payments_up_to(as_of: date) -> Select:
    return (
        select(Payment.invoice_id, func.sum(Payment.amount).label("paid"))
        .where(Payment.payment_date <= as_of)
        .group_by(Payment.invoice_id)
    )


def open_invoices(session: Session, business_id: uuid.UUID, as_of: date) -> list[OpenInvoice]:
    """Issued invoices with a balance still outstanding at the end of `as_of`."""
    paid = _payments_up_to(as_of).subquery()
    amount_paid = func.coalesce(paid.c.paid, ZERO)
    rows = session.execute(
        select(
            Invoice.id,
            Invoice.customer_id,
            Customer.name,
            Invoice.issue_date,
            Invoice.due_date,
            Invoice.total_amount,
            amount_paid,
        )
        .join(Customer, Customer.id == Invoice.customer_id)
        .outerjoin(paid, paid.c.invoice_id == Invoice.id)
        .where(
            Invoice.business_id == business_id,
            Invoice.status == InvoiceStatus.ISSUED,
            Invoice.issue_date <= as_of,
            Invoice.total_amount > amount_paid,
        )
    ).all()
    return [OpenInvoice(*row) for row in rows]


def total_receivables(session: Session, business_id: uuid.UUID, as_of: date) -> Decimal:
    paid = _payments_up_to(as_of).subquery()
    outstanding = Invoice.total_amount - func.coalesce(paid.c.paid, ZERO)
    return session.execute(
        select(func.coalesce(func.sum(func.greatest(outstanding, ZERO)), ZERO))
        .outerjoin(paid, paid.c.invoice_id == Invoice.id)
        .where(
            Invoice.business_id == business_id,
            Invoice.status == InvoiceStatus.ISSUED,
            Invoice.issue_date <= as_of,
        )
    ).scalar_one()


# --- Inventory -----------------------------------------------------------------------------


def stock_positions(session: Session, business_id: uuid.UUID) -> list[tuple[Product, int, int]]:
    """Current (product, quantity on hand, reorder level) summed across locations."""
    rows = session.execute(
        select(
            Product, func.sum(InventoryItem.quantity_on_hand), func.sum(InventoryItem.reorder_level)
        )
        .join(InventoryItem, InventoryItem.product_id == Product.id)
        .where(Product.business_id == business_id, Product.is_active.is_(True))
        .group_by(Product.id)
        .order_by(Product.name)
    ).all()
    return [(product, int(qty), int(level)) for product, qty, level in rows]


def units_received_since(
    session: Session, business_id: uuid.UUID, after: date
) -> dict[uuid.UUID, int]:
    """Units received per product on dates strictly after `after`."""
    rows = session.execute(
        select(PurchaseOrderItem.product_id, func.sum(PurchaseOrderItem.quantity))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .where(
            PurchaseOrder.business_id == business_id,
            PurchaseOrder.status == PurchaseOrderStatus.RECEIVED,
            PurchaseOrder.received_date > after,
        )
        .group_by(PurchaseOrderItem.product_id)
    ).all()
    return {pid: int(units) for pid, units in rows}


def units_sold_since(session: Session, business_id: uuid.UUID, after: date) -> dict[uuid.UUID, int]:
    rows = session.execute(
        select(SaleItem.product_id, func.sum(SaleItem.quantity))
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(
            Sale.business_id == business_id,
            Sale.status == SaleStatus.COMPLETED,
            Sale.sale_date > after,
        )
        .group_by(SaleItem.product_id)
    ).all()
    return {pid: int(units) for pid, units in rows}


def units_on_order(session: Session, business_id: uuid.UUID) -> dict[uuid.UUID, int]:
    rows = session.execute(
        select(PurchaseOrderItem.product_id, func.sum(PurchaseOrderItem.quantity))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .where(
            PurchaseOrder.business_id == business_id,
            PurchaseOrder.status == PurchaseOrderStatus.ORDERED,
        )
        .group_by(PurchaseOrderItem.product_id)
    ).all()
    return {pid: int(units) for pid, units in rows}


def daily_stock_movement_value(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> tuple[dict[date, Decimal], dict[date, Decimal]]:
    """(inbound value by receipt date, outbound value at cost by sale date)."""
    inbound_rows = session.execute(
        select(PurchaseOrder.received_date, func.sum(PurchaseOrderItem.line_total))
        .join(PurchaseOrderItem, PurchaseOrderItem.purchase_order_id == PurchaseOrder.id)
        .where(
            PurchaseOrder.business_id == business_id,
            PurchaseOrder.status == PurchaseOrderStatus.RECEIVED,
            PurchaseOrder.received_date.between(span.start, span.end),
        )
        .group_by(PurchaseOrder.received_date)
    ).all()
    outbound_rows = session.execute(
        select(Sale.sale_date, func.sum(SaleItem.quantity * SaleItem.unit_cost))
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .where(*_completed_sales_in(business_id, span))
        .group_by(Sale.sale_date)
    ).all()
    return dict(inbound_rows), dict(outbound_rows)


def overdue_purchase_orders(
    session: Session, business_id: uuid.UUID, today: date
) -> list[tuple[str, str, date]]:
    """(po_number, supplier name, expected date) for open POs past their expected date."""
    rows = session.execute(
        select(PurchaseOrder.po_number, Supplier.name, PurchaseOrder.expected_date)
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .where(
            PurchaseOrder.business_id == business_id,
            PurchaseOrder.status == PurchaseOrderStatus.ORDERED,
            PurchaseOrder.expected_date < today,
        )
        .order_by(PurchaseOrder.expected_date)
    ).all()
    return [(po_number, supplier, expected) for po_number, supplier, expected in rows]


def delayed_delivery_count(session: Session, business_id: uuid.UUID) -> int:
    return session.execute(
        select(func.count(Delivery.id)).where(
            Delivery.business_id == business_id, Delivery.status == DeliveryStatus.DELAYED
        )
    ).scalar_one()


# --- Transactions --------------------------------------------------------------------------


def transaction_page(
    session: Session,
    business_id: uuid.UUID,
    span: DateRange,
    today: date,
    page: int,
    page_size: int,
    *,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[int, list]:
    """Sales in the range, newest first, with payment status derived as of `today`.

    Optional filters: a derived payment status, and a case-insensitive search on the sale
    number or customer name."""
    paid = _payments_up_to(today).subquery()
    amount_paid = func.coalesce(paid.c.paid, ZERO)
    status = case(
        (Sale.status == SaleStatus.CANCELLED, "cancelled"),
        (amount_paid >= Sale.total_amount, "paid"),
        (amount_paid > 0, "partially_paid"),
        (Invoice.due_date < today, "overdue"),
        else_="unpaid",
    )
    filters = [Sale.business_id == business_id, Sale.sale_date.between(span.start, span.end)]
    if status_filter:
        filters.append(status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(or_(Sale.sale_number.ilike(pattern), Customer.name.ilike(pattern)))
    base_filter = and_(*filters)

    def joined(stmt: Select) -> Select:
        return (
            stmt.join(Customer, Customer.id == Sale.customer_id)
            .outerjoin(Invoice, Invoice.sale_id == Sale.id)
            .outerjoin(paid, paid.c.invoice_id == Invoice.id)
            .where(base_filter)
        )

    total = session.execute(joined(select(func.count(Sale.id)).select_from(Sale))).scalar_one()
    rows = session.execute(
        joined(
            select(
                Sale.id,
                Sale.sale_number,
                Sale.sale_date,
                Customer.name,
                Sale.total_amount,
                amount_paid.label("amount_paid"),
                status.label("status"),
            )
        )
        .order_by(Sale.sale_date.desc(), Sale.sale_number.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return total, rows


def sale_item_summaries(
    session: Session, sale_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[str, int]]:
    """For each sale: (name of its largest line by value, number of lines)."""
    if not sale_ids:
        return {}
    ranked = (
        select(
            SaleItem.sale_id,
            Product.name,
            func.row_number()
            .over(partition_by=SaleItem.sale_id, order_by=SaleItem.line_total.desc())
            .label("rank"),
            func.count().over(partition_by=SaleItem.sale_id).label("line_count"),
        )
        .join(Product, Product.id == SaleItem.product_id)
        .where(SaleItem.sale_id.in_(sale_ids))
        .subquery()
    )
    rows = session.execute(
        select(ranked.c.sale_id, ranked.c.name, ranked.c.line_count).where(ranked.c.rank == 1)
    ).all()
    return {sale_id: (name, int(count)) for sale_id, name, count in rows}
