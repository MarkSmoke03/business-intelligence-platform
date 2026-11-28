"""Inventory page: stock for every SKU, purchase orders and supplier performance."""

import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.metrics import inventory_value, quantize_money, safe_ratio, stock_status
from app.domain.periods import DateRange, ReportingPeriod
from app.models import PurchaseOrder, Supplier
from app.models.enums import PurchaseOrderStatus
from app.schemas import sections as s
from app.services.analytics import queries as q
from app.services.analytics.dashboard import period_out

ZERO = Decimal("0")
SLOW_MOVING_COVER_DAYS = 90
RECENT_RECEIPTS = 15


@dataclass
class _SupplierTally:
    supplier: Supplier
    received: int = 0
    on_time: int = 0
    delays: list[int] = field(default_factory=list)
    spend: Decimal = ZERO
    open_orders: int = 0
    open_value: Decimal = ZERO

    def to_schema(self) -> s.SupplierPerformance:
        return s.SupplierPerformance(
            supplier_id=self.supplier.id,
            name=self.supplier.name,
            city=self.supplier.city,
            lead_time_days=self.supplier.lead_time_days,
            orders_received=self.received,
            on_time_rate_pct=safe_ratio(self.on_time, self.received),
            average_delay_days=round(sum(self.delays) / len(self.delays), 1)
            if self.delays
            else None,
            spend=quantize_money(self.spend),
            open_orders=self.open_orders,
            open_value=quantize_money(self.open_value),
        )


def _po_row(po: PurchaseOrder, supplier: str, today: date) -> s.PurchaseOrderRow:
    if po.received_date is not None:
        late = max((po.received_date - po.expected_date).days, 0)
    else:
        late = max((today - po.expected_date).days, 0)
    return s.PurchaseOrderRow(
        purchase_order_id=po.id,
        po_number=po.po_number,
        supplier_name=supplier,
        order_date=po.order_date,
        expected_date=po.expected_date,
        received_date=po.received_date,
        paid_date=po.paid_date,
        status=po.status,
        total_amount=po.total_amount,
        days_late=late,
    )


def build_inventory_overview(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    today: date,
) -> s.InventoryOverviewOut:
    positions = q.stock_positions(session, business_id)
    on_order = q.units_on_order(session, business_id)
    recent = DateRange(today - timedelta(days=29), today)
    sold_30d = q.product_sales(session, business_id, recent)

    stock = []
    for product, qty, level in positions:
        avg = sold_30d.get(product.id, (0, ZERO, ZERO))[0] / recent.days
        cover = round(qty / avg, 1) if avg > 0 else None
        stock.append(
            s.StockRow(
                product_id=product.id,
                sku=product.sku,
                name=product.name,
                category=product.category,
                unit_of_measure=product.unit_of_measure,
                quantity_on_hand=qty,
                reorder_level=level,
                unit_cost=product.unit_cost,
                value=quantize_money(product.unit_cost * qty),
                avg_daily_units_sold=round(avg, 1),
                days_of_cover=cover,
                on_order_quantity=on_order.get(product.id, 0),
                status=stock_status(qty, level),
                slow_moving=qty > 0
                and (avg == 0 or (cover is not None and cover > SLOW_MOVING_COVER_DAYS)),
            )
        )
    stock.sort(key=lambda r: r.value, reverse=True)

    po_rows = session.execute(
        select(PurchaseOrder, Supplier.name)
        .join(Supplier, Supplier.id == PurchaseOrder.supplier_id)
        .where(PurchaseOrder.business_id == business_id)
        .order_by(PurchaseOrder.order_date.desc())
    ).all()
    open_orders = [
        _po_row(po, name, today) for po, name in po_rows if po.status == PurchaseOrderStatus.ORDERED
    ]
    receipts = [
        _po_row(po, name, today)
        for po, name in po_rows
        if po.status == PurchaseOrderStatus.RECEIVED and po.received_date is not None
    ]
    receipts.sort(key=lambda r: r.received_date or date.min, reverse=True)

    # Supplier performance over the selected period (orders received in it).
    span = period.current
    tallies = {
        supplier.id: _SupplierTally(supplier)
        for supplier in session.scalars(select(Supplier).where(Supplier.business_id == business_id))
    }
    for po, _ in po_rows:
        tally = tallies.get(po.supplier_id)
        if tally is None:
            continue
        if po.status == PurchaseOrderStatus.ORDERED:
            tally.open_orders += 1
            tally.open_value += po.total_amount
        elif po.received_date is not None and span.contains(po.received_date):
            tally.received += 1
            tally.spend += po.total_amount
            delay = (po.received_date - po.expected_date).days
            if delay <= 0:
                tally.on_time += 1
            else:
                tally.delays.append(delay)
    performance = sorted(
        (t.to_schema() for t in tallies.values() if t.received or t.open_orders),
        key=lambda p: p.spend,
        reverse=True,
    )

    return s.InventoryOverviewOut(
        period=period_out(period, preset),
        as_of=today,
        total_value=inventory_value((qty, p.unit_cost) for p, qty, _ in positions),
        stock=stock,
        open_purchase_orders=open_orders,
        recent_receipts=receipts[:RECENT_RECEIPTS],
        suppliers=performance,
    )
