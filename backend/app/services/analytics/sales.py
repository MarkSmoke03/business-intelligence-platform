"""Sales page: revenue breakdowns, top customers and delivery performance."""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.domain.metrics import percentage_change, quantize_money, safe_ratio
from app.domain.periods import DateRange, ReportingPeriod
from app.models import Customer, Delivery, Sale, SaleItem
from app.models.enums import DeliveryStatus, SaleStatus
from app.schemas import sections as s
from app.services.analytics import queries as q
from app.services.analytics.dashboard import period_out

ZERO = Decimal("0")

TYPE_LABELS = {
    "retail": "Retail",
    "wholesale": "Wholesale",
    "institutional": "Institutional",
    "hospitality": "Hospitality",
    "agri_dealer": "Agro-dealers",
}


def _completed(business_id: uuid.UUID, span: DateRange) -> list[ColumnElement[bool]]:
    return [
        Sale.business_id == business_id,
        Sale.status == SaleStatus.COMPLETED,
        Sale.sale_date.between(span.start, span.end),
    ]


def _by_customer_attr(
    session: Session, business_id: uuid.UUID, span: DateRange, column: ColumnElement[str]
) -> dict[str, Decimal]:
    rows = session.execute(
        select(column, func.sum(Sale.total_amount))
        .join(Customer, Customer.id == Sale.customer_id)
        .where(*_completed(business_id, span))
        .group_by(column)
    ).all()
    return {str(key) if key is not None else "unknown": total for key, total in rows}


def breakdown(
    current: dict[str, Decimal], previous: dict[str, Decimal], labels: dict[str, str] | None = None
) -> list[s.BreakdownRow]:
    """Rows for every key seen in either period, largest current revenue first."""
    total = sum(current.values(), ZERO)
    rows = [
        s.BreakdownRow(
            key=key,
            label=(labels or {}).get(key, "Unknown" if key == "unknown" else key),
            revenue=current.get(key, ZERO),
            previous_revenue=previous.get(key, ZERO),
            change_pct=percentage_change(current.get(key, ZERO), previous.get(key, ZERO)),
            share_pct=safe_ratio(current.get(key, ZERO), total),
        )
        for key in set(current) | set(previous)
    ]
    return sorted(rows, key=lambda r: (r.revenue, r.previous_revenue), reverse=True)


@dataclass
class _CityTally:
    due: int = 0
    late: int = 0
    delays: list[int] = field(default_factory=list)


def _average(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def _deliveries(session: Session, business_id: uuid.UUID, span: DateRange) -> s.DeliveryPerformance:
    """Classify deliveries scheduled in the period. "Due" = everything except those still
    scheduled or in transit; the on-time rate is measured against deliveries that were due."""
    rows = session.execute(
        select(
            Delivery.status,
            Delivery.destination_city,
            Delivery.scheduled_date,
            Delivery.delivered_date,
        ).where(
            Delivery.business_id == business_id,
            Delivery.scheduled_date.between(span.start, span.end),
        )
    ).all()
    on_time = late = delayed = failed = pending = 0
    delays: list[int] = []
    cities: dict[str, _CityTally] = defaultdict(_CityTally)
    for status, city, scheduled, delivered in rows:
        if status in (DeliveryStatus.SCHEDULED, DeliveryStatus.IN_TRANSIT):
            pending += 1
            continue
        tally = cities[city]
        tally.due += 1
        if status == DeliveryStatus.DELIVERED and delivered is not None:
            if delivered <= scheduled:
                on_time += 1
            else:
                late += 1
                tally.late += 1
                delays.append((delivered - scheduled).days)
                tally.delays.append((delivered - scheduled).days)
        elif status == DeliveryStatus.DELAYED:
            delayed += 1
            tally.late += 1
        else:
            failed += 1
    by_city = sorted(
        (
            s.CityDeliveries(
                city=city,
                deliveries=t.due,
                late=t.late,
                late_rate_pct=safe_ratio(t.late, t.due),
                average_delay_days=_average(t.delays),
            )
            for city, t in cities.items()
        ),
        key=lambda c: (c.late_rate_pct or 0, c.deliveries),
        reverse=True,
    )
    return s.DeliveryPerformance(
        scheduled=len(rows),
        on_time=on_time,
        late=late,
        delayed=delayed,
        failed=failed,
        pending=pending,
        on_time_rate_pct=safe_ratio(on_time, on_time + late + delayed + failed),
        average_delay_days=_average(delays),
        by_city=by_city[:8],
    )


def build_sales_overview(
    session: Session, business_id: uuid.UUID, period: ReportingPeriod, preset: str | None
) -> s.SalesOverviewOut:
    cur, prev = period.current, period.previous
    revenue, orders = q.revenue_and_orders(session, business_id, cur)
    prev_revenue, prev_orders = q.revenue_and_orders(session, business_id, prev)
    units = session.execute(
        select(func.coalesce(func.sum(SaleItem.quantity), 0))
        .join(Sale, Sale.id == SaleItem.sale_id)
        .where(*_completed(business_id, cur))
    ).scalar_one()
    cancelled = session.execute(
        select(func.count(Sale.id)).where(
            Sale.business_id == business_id,
            Sale.status == SaleStatus.CANCELLED,
            Sale.sale_date.between(cur.start, cur.end),
        )
    ).scalar_one()

    top_rows = session.execute(
        select(
            Customer.id,
            Customer.name,
            Customer.customer_type,
            func.sum(Sale.total_amount),
            func.count(Sale.id),
        )
        .join(Customer, Customer.id == Sale.customer_id)
        .where(*_completed(business_id, cur))
        .group_by(Customer.id)
        .order_by(func.sum(Sale.total_amount).desc())
        .limit(10)
    ).all()
    prev_by_customer = {
        cid: total
        for cid, total in session.execute(
            select(Sale.customer_id, func.sum(Sale.total_amount))
            .where(*_completed(business_id, prev), Sale.customer_id.in_([r[0] for r in top_rows]))
            .group_by(Sale.customer_id)
        ).all()
    }

    return s.SalesOverviewOut(
        period=period_out(period, preset),
        totals=s.SalesTotals(
            revenue=revenue,
            previous_revenue=prev_revenue,
            orders=orders,
            previous_orders=prev_orders,
            units=int(units),
            average_order_value=quantize_money(revenue / orders) if orders else ZERO,
            previous_average_order_value=quantize_money(prev_revenue / prev_orders)
            if prev_orders
            else ZERO,
            cancelled_orders=cancelled,
        ),
        by_category=breakdown(
            q.revenue_by_category(session, business_id, cur),
            q.revenue_by_category(session, business_id, prev),
        ),
        by_customer_type=breakdown(
            _by_customer_attr(session, business_id, cur, Customer.customer_type),
            _by_customer_attr(session, business_id, prev, Customer.customer_type),
            TYPE_LABELS,
        ),
        by_province=breakdown(
            _by_customer_attr(session, business_id, cur, Customer.province),
            _by_customer_attr(session, business_id, prev, Customer.province),
        ),
        top_customers=[
            s.TopCustomer(
                customer_id=cid,
                name=name,
                customer_type=ctype,
                revenue=total,
                orders=count,
                share_pct=safe_ratio(total, revenue),
                change_pct=percentage_change(total, prev_by_customer.get(cid, ZERO)),
            )
            for cid, name, ctype, total, count in top_rows
        ],
        deliveries=_deliveries(session, business_id, cur),
    )
