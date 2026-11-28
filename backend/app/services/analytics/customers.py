"""Customers page: account list with balances and payment behaviour, and customer profiles.

Average days to pay = amount-weighted mean of (payment date − invoice issue date) over
payments received in the last 365 days. Weighting by amount stops a small, slow invoice from
dominating a customer who pays large invoices promptly.
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.metrics import invoice_age_days, percentage_change, quantize_money, safe_ratio
from app.domain.periods import DateRange, ReportingPeriod
from app.models import Customer, Delivery, Invoice, Payment, Product, Sale, SaleItem
from app.models.enums import InvoiceStatus, SaleStatus
from app.schemas import sections as s
from app.services.analytics import queries as q
from app.services.analytics.dashboard import period_out

ZERO = Decimal("0")


def _revenue_by_customer(
    session: Session, business_id: uuid.UUID, span: DateRange
) -> dict[uuid.UUID, tuple[Decimal, int]]:
    rows = session.execute(
        select(Sale.customer_id, func.sum(Sale.total_amount), func.count(Sale.id))
        .where(
            Sale.business_id == business_id,
            Sale.status == SaleStatus.COMPLETED,
            Sale.sale_date.between(span.start, span.end),
        )
        .group_by(Sale.customer_id)
    ).all()
    return {cid: (total, count) for cid, total, count in rows}


def average_days_to_pay(
    session: Session, business_id: uuid.UUID, today: date, customer_id: uuid.UUID | None = None
) -> dict[uuid.UUID, float]:
    days = Payment.payment_date - Invoice.issue_date  # PostgreSQL: date - date = integer days
    stmt = (
        select(Invoice.customer_id, func.sum(Payment.amount * days), func.sum(Payment.amount))
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .where(
            Payment.business_id == business_id,
            Payment.payment_date > today - timedelta(days=365),
            Payment.payment_date <= today,
        )
        .group_by(Invoice.customer_id)
    )
    if customer_id is not None:
        stmt = stmt.where(Invoice.customer_id == customer_id)
    return {
        cid: round(float(weighted / amount), 1)
        for cid, weighted, amount in session.execute(stmt).all()
        if amount
    }


def build_customers(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    today: date,
) -> s.CustomersOut:
    current = _revenue_by_customer(session, business_id, period.current)
    previous = _revenue_by_customer(session, business_id, period.previous)
    balances: dict[uuid.UUID, list[Decimal]] = defaultdict(lambda: [ZERO, ZERO])
    for invoice in q.open_invoices(session, business_id, today):
        balance = balances[invoice.customer_id]
        balance[0] += invoice.outstanding
        if invoice.due_date < today:
            balance[1] += invoice.outstanding
    pay_days = average_days_to_pay(session, business_id, today)
    last_orders = dict(
        session.execute(
            select(Sale.customer_id, func.max(Sale.sale_date))
            .where(Sale.business_id == business_id, Sale.status == SaleStatus.COMPLETED)
            .group_by(Sale.customer_id)
        ).all()
    )

    rows = []
    for c in session.scalars(select(Customer).where(Customer.business_id == business_id)):
        revenue, orders = current.get(c.id, (ZERO, 0))
        prev_revenue = previous.get(c.id, (ZERO, 0))[0]
        outstanding, overdue = balances[c.id]
        rows.append(
            s.CustomerRow(
                customer_id=c.id,
                code=c.code,
                name=c.name,
                customer_type=c.customer_type,
                city=c.city,
                province=c.province,
                revenue=revenue,
                previous_revenue=prev_revenue,
                change_pct=percentage_change(revenue, prev_revenue),
                orders=orders,
                outstanding=quantize_money(outstanding),
                overdue=quantize_money(overdue),
                credit_limit=c.credit_limit,
                credit_used_pct=safe_ratio(outstanding, c.credit_limit),
                average_days_to_pay=pay_days.get(c.id),
                last_order_date=last_orders.get(c.id),
                imported=c.data_import_id is not None,
                is_active=c.is_active,
            )
        )
    rows.sort(key=lambda r: (r.revenue, r.outstanding), reverse=True)
    return s.CustomersOut(period=period_out(period, preset), customers=rows)


def _months_back(today: date, count: int) -> list[date]:
    first = today.replace(day=1)
    months = []
    for _ in range(count):
        months.append(first)
        first = (first - timedelta(days=1)).replace(day=1)
    return list(reversed(months))


def build_customer_profile(
    session: Session, business_id: uuid.UUID, customer_id: uuid.UUID, today: date
) -> s.CustomerProfileOut:
    customer = session.get(Customer, customer_id)
    if customer is None or customer.business_id != business_id:
        raise NotFoundError("Customer not found.")

    completed = [Sale.customer_id == customer_id, Sale.status == SaleStatus.COMPLETED]
    lifetime, first_order, last_order = session.execute(
        select(
            func.coalesce(func.sum(Sale.total_amount), ZERO),
            func.min(Sale.sale_date),
            func.max(Sale.sale_date),
        ).where(*completed)
    ).one()
    year = DateRange(today - timedelta(days=364), today)
    revenue_12m, orders_12m = session.execute(
        select(func.coalesce(func.sum(Sale.total_amount), ZERO), func.count(Sale.id)).where(
            *completed, Sale.sale_date.between(year.start, year.end)
        )
    ).one()

    months = _months_back(today, 12)
    month_col = func.date_trunc("month", Sale.sale_date).cast(Sale.sale_date.type)
    by_month = {
        m: (total, count)
        for m, total, count in session.execute(
            select(month_col, func.sum(Sale.total_amount), func.count(Sale.id))
            .where(*completed, Sale.sale_date >= months[0])
            .group_by(month_col)
        ).all()
    }

    paid = (
        select(Payment.invoice_id, func.sum(Payment.amount).label("paid"))
        .where(Payment.payment_date <= today)
        .group_by(Payment.invoice_id)
        .subquery()
    )
    amount_paid = func.coalesce(paid.c.paid, ZERO)
    invoices = session.execute(
        select(Invoice, amount_paid)
        .outerjoin(paid, paid.c.invoice_id == Invoice.id)
        .where(
            Invoice.customer_id == customer_id,
            Invoice.status == InvoiceStatus.ISSUED,
            Invoice.total_amount > amount_paid,
        )
        .order_by(Invoice.issue_date)
    ).all()
    open_invoices = [
        s.CustomerInvoice(
            invoice_id=inv.id,
            invoice_number=inv.invoice_number,
            issue_date=inv.issue_date,
            due_date=inv.due_date,
            total_amount=inv.total_amount,
            amount_paid=paid_amount,
            outstanding=inv.total_amount - paid_amount,
            age_days=invoice_age_days(inv.issue_date, today),
            days_overdue=max((today - inv.due_date).days, 0),
        )
        for inv, paid_amount in invoices
    ]
    outstanding = sum((i.outstanding for i in open_invoices), ZERO)
    overdue = sum((i.outstanding for i in open_invoices if i.days_overdue > 0), ZERO)

    status = case(
        (Sale.status == SaleStatus.CANCELLED, "cancelled"),
        (amount_paid >= Sale.total_amount, "paid"),
        (amount_paid > 0, "partially_paid"),
        (Invoice.due_date < today, "overdue"),
        else_="unpaid",
    )
    item_count = (
        select(func.count(SaleItem.id)).where(SaleItem.sale_id == Sale.id).scalar_subquery()
    )
    delivery_status = (
        select(Delivery.status)
        .where(Delivery.sale_id == Sale.id)
        .order_by(Delivery.scheduled_date.desc())  # the latest delivery for the order
        .limit(1)
        .scalar_subquery()
    )
    recent = session.execute(
        select(
            Sale.id,
            Sale.sale_number,
            Sale.sale_date,
            Sale.total_amount,
            item_count,
            status,
            delivery_status,
        )
        .outerjoin(Invoice, Invoice.sale_id == Sale.id)
        .outerjoin(paid, paid.c.invoice_id == Invoice.id)
        .where(Sale.customer_id == customer_id)
        .order_by(Sale.sale_date.desc(), Sale.sale_number.desc())
        .limit(10)
    ).all()

    products = session.execute(
        select(Product.id, Product.name, func.sum(SaleItem.quantity), func.sum(SaleItem.line_total))
        .join(SaleItem, SaleItem.product_id == Product.id)
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(*completed, Sale.sale_date.between(year.start, year.end))
        .group_by(Product.id)
        .order_by(func.sum(SaleItem.line_total).desc())
        .limit(5)
    ).all()

    return s.CustomerProfileOut(
        customer_id=customer.id,
        code=customer.code,
        name=customer.name,
        customer_type=customer.customer_type,
        city=customer.city,
        province=customer.province,
        phone=customer.phone,
        email=customer.email,
        payment_terms_days=customer.payment_terms_days,
        credit_limit=customer.credit_limit,
        customer_since=customer.customer_since,
        imported=customer.data_import_id is not None,
        as_of=today,
        lifetime_revenue=lifetime,
        revenue_12m=revenue_12m,
        orders_12m=orders_12m,
        outstanding=quantize_money(outstanding),
        overdue=quantize_money(overdue),
        credit_used_pct=safe_ratio(outstanding, customer.credit_limit),
        average_days_to_pay=average_days_to_pay(session, business_id, today, customer_id).get(
            customer_id
        ),
        first_order_date=first_order,
        last_order_date=last_order,
        monthly_revenue=[
            s.MonthlyRevenue(
                month=m, revenue=by_month.get(m, (ZERO, 0))[0], orders=by_month.get(m, (ZERO, 0))[1]
            )
            for m in months
        ],
        open_invoices=open_invoices,
        recent_orders=[
            s.CustomerOrder(
                sale_id=sid,
                sale_number=number,
                sale_date=day,
                amount=amount,
                item_count=items,
                status=st,
                delivery_status=dstatus,
            )
            for sid, number, day, amount, items, st, dstatus in recent
        ],
        top_products=[
            s.CustomerProduct(product_id=pid, name=name, units=int(units), revenue=revenue)
            for pid, name, units, revenue in products
        ],
    )
