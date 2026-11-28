"""Builds each Overview dashboard panel from the aggregate queries.

Services return Pydantic schemas directly: they are the boundary between business logic and
the HTTP layer, and keeping one shape avoids a second set of near-identical dataclasses.
"""

import math
import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain import formatting as fmt
from app.domain.metrics import (
    AGEING_BUCKET_ORDER,
    AgeingBucket,
    Polarity,
    ProfitBreakdown,
    StockStatus,
    classify_change,
    inventory_value,
    percentage_change,
    quantity_at_date,
    quantize_money,
    safe_ratio,
    stock_status,
)
from app.domain.periods import DateRange, ReportingPeriod
from app.domain.receivables import summarise_receivables
from app.domain.timeseries import (
    Granularity,
    allowed_granularities,
    build_buckets,
    default_granularity,
    sum_range,
)
from app.models.enums import ExpenseCategory
from app.schemas import dashboard as s
from app.schemas.common import DateRangeOut, PageMeta, PeriodOut
from app.services.analytics import queries as q

ZERO = Decimal("0")


def period_out(period: ReportingPeriod, preset: str | None) -> PeriodOut:
    def out(r: DateRange) -> DateRangeOut:
        return DateRangeOut(start=r.start, end=r.end, days=r.days)

    return PeriodOut(preset=preset, current=out(period.current), previous=out(period.previous))


def _kpi(
    key: s.KpiKey,
    label: str,
    value: Decimal,
    previous: Decimal,
    polarity: Polarity,
    context: str,
    definition: str,
    value_format: s.KpiFormat = "currency",
) -> s.Kpi:
    change = percentage_change(value, previous)
    direction, sentiment = classify_change(change, polarity)
    return s.Kpi(
        key=key,
        label=label,
        format=value_format,
        value=value,
        previous_value=previous,
        change_pct=change,
        direction=direction,
        sentiment=sentiment,
        context=context,
        definition=definition,
    )


# --- KPIs ----------------------------------------------------------------------------------


def _inventory_value_at(
    session: Session, business_id: uuid.UUID, as_of: date, today: date
) -> tuple[Decimal, list]:
    """Inventory value at cost at the end of `as_of`, reconstructed from movements since."""
    positions = q.stock_positions(session, business_id)
    if as_of >= today:
        lines = [(qty, product.unit_cost) for product, qty, _ in positions]
        return inventory_value(lines), positions
    received = q.units_received_since(session, business_id, as_of)
    sold = q.units_sold_since(session, business_id, as_of)
    lines = [
        (
            quantity_at_date(qty, received.get(product.id, 0), sold.get(product.id, 0)),
            product.unit_cost,
        )
        for product, qty, _ in positions
    ]
    return inventory_value(lines), positions


def build_kpis(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    today: date,
) -> s.KpisOut:
    cur, prev = period.current, period.previous

    revenue, orders = q.revenue_and_orders(session, business_id, cur)
    prev_revenue, prev_orders = q.revenue_and_orders(session, business_id, prev)
    cur_profit = ProfitBreakdown(
        revenue,
        q.cost_of_goods_sold(session, business_id, cur),
        sum(q.expenses_by_category(session, business_id, cur).values(), ZERO),
    )
    prev_profit = ProfitBreakdown(
        prev_revenue,
        q.cost_of_goods_sold(session, business_id, prev),
        sum(q.expenses_by_category(session, business_id, prev).values(), ZERO),
    )

    # Revenue context: which product category moved revenue the most?
    cur_cat = q.revenue_by_category(session, business_id, cur)
    prev_cat = q.revenue_by_category(session, business_id, prev)
    deltas = {c: cur_cat.get(c, ZERO) - prev_cat.get(c, ZERO) for c in set(cur_cat) | set(prev_cat)}
    if deltas:
        top_cat = max(deltas, key=lambda c: abs(deltas[c]))
        revenue_context = (
            f"{top_cat} drove the largest change ({fmt.format_signed_compact_zmw(deltas[top_cat])})"
        )
    else:
        revenue_context = "No sales recorded in either period"

    # Expense context: which category grew the most?
    cur_exp = q.expenses_by_category(session, business_id, cur)
    prev_exp = q.expenses_by_category(session, business_id, prev)
    growth = {c: cur_exp[c] - prev_exp[c] for c in ExpenseCategory}
    worst = max(growth, key=lambda c: growth[c])
    if growth[worst] > 0:
        change = percentage_change(cur_exp[worst], prev_exp[worst])
        pct = f" {fmt.format_pct(change)}" if change is not None else ""
        amount = fmt.format_signed_compact_zmw(growth[worst])
        expense_context = f"{worst.value.capitalize()}{pct} ({amount}) — largest increase"
    else:
        expense_context = "No category increased versus the previous period"

    # Profit context
    margin, prev_margin = cur_profit.net_margin_pct, prev_profit.net_margin_pct
    if margin is not None:
        prev_text = f" vs {prev_margin:.1f}%" if prev_margin is not None else ""
        profit_context = f"Net margin {margin:.1f}%{prev_text}"
    else:
        profit_context = "No revenue in this period"

    # Receivables (balances at the end of each period)
    receivables_now = q.open_invoices(session, business_id, cur.end)
    receivables_total = quantize_money(sum((i.outstanding for i in receivables_now), ZERO))
    prev_receivables = q.total_receivables(session, business_id, prev.end)
    overdue = [i for i in receivables_now if i.due_date < cur.end]
    overdue_total = sum((i.outstanding for i in overdue), ZERO)
    overdue_customers = len({i.customer_id for i in overdue})
    receivables_context = (
        f"{fmt.format_compact_zmw(overdue_total)} overdue across "
        f"{fmt.pluralise(overdue_customers, 'customer')}"
    )

    # Inventory (value at each period end)
    stock_value, positions = _inventory_value_at(session, business_id, cur.end, today)
    prev_stock_value, _ = _inventory_value_at(session, business_id, prev.end, today)
    statuses = [stock_status(qty, level) for _, qty, level in positions]
    low = statuses.count(StockStatus.LOW_STOCK)
    out = statuses.count(StockStatus.OUT_OF_STOCK)
    inventory_context = f"{fmt.pluralise(low, 'SKU')} low, {out} out of stock"

    aov = quantize_money(revenue / orders) if orders else ZERO
    prev_aov = quantize_money(prev_revenue / prev_orders) if prev_orders else ZERO
    aov_change = percentage_change(aov, prev_aov)
    orders_context = f"Average order {fmt.format_compact_zmw(aov)}" + (
        f" ({fmt.format_pct(aov_change)})" if aov_change is not None else ""
    )

    kpis = [
        _kpi(
            "revenue",
            "Total Revenue",
            revenue,
            prev_revenue,
            Polarity.HIGHER_IS_BETTER,
            revenue_context,
            "Sum of completed sales dated in the period. VAT is not modelled.",
        ),
        _kpi(
            "expenses",
            "Total Expenses",
            cur_profit.operating_expenses,
            prev_profit.operating_expenses,
            Polarity.LOWER_IS_BETTER,
            expense_context,
            "Operating expenses dated in the period. Excludes cost of goods sold.",
        ),
        _kpi(
            "net_profit",
            "Net Profit",
            cur_profit.net_profit,
            prev_profit.net_profit,
            Polarity.HIGHER_IS_BETTER,
            profit_context,
            "Revenue − cost of goods sold − operating expenses.",
        ),
        _kpi(
            "receivables",
            "Outstanding Receivables",
            receivables_total,
            prev_receivables,
            Polarity.LOWER_IS_BETTER,
            receivables_context,
            "Unpaid invoice balances at the end of the period.",
        ),
        _kpi(
            "inventory_value",
            "Inventory Value",
            stock_value,
            prev_stock_value,
            Polarity.NEUTRAL,
            inventory_context,
            "Stock on hand at the end of the period, valued at current unit cost.",
        ),
        _kpi(
            "orders",
            "Total Orders",
            Decimal(orders),
            Decimal(prev_orders),
            Polarity.HIGHER_IS_BETTER,
            orders_context,
            "Number of completed (non-cancelled) sales in the period.",
            value_format="count",
        ),
    ]
    return s.KpisOut(period=period_out(period, preset), kpis=kpis)


# --- Revenue trend -------------------------------------------------------------------------


def build_revenue_trend(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    granularity: Granularity | None,
) -> s.RevenueTrendOut:
    allowed = allowed_granularities(period.current)
    chosen = granularity if granularity in allowed else default_granularity(period.current)

    span = DateRange(period.previous.start, period.current.end)
    daily = q.daily_revenue_and_orders(session, business_id, span)
    revenue_by_day = {d: v[0] for d, v in daily.items()}
    orders_by_day = {d: Decimal(v[1]) for d, v in daily.items()}

    points = [
        s.TrendPoint(
            start=b.current.start,
            end=b.current.end,
            days=b.current.days,
            is_partial=b.is_partial,
            revenue=sum_range(revenue_by_day, b.current),
            previous_revenue=sum_range(revenue_by_day, b.previous),
            orders=int(sum_range(orders_by_day, b.current)),
            previous_orders=int(sum_range(orders_by_day, b.previous)),
        )
        for b in build_buckets(period.current, chosen)
    ]
    return s.RevenueTrendOut(
        period=period_out(period, preset),
        granularity=chosen,
        available_granularities=allowed,
        total_revenue=sum_range(revenue_by_day, period.current),
        previous_total_revenue=sum_range(revenue_by_day, period.previous),
        points=points,
    )


# --- Expenses ------------------------------------------------------------------------------


def build_expense_breakdown(
    session: Session, business_id: uuid.UUID, period: ReportingPeriod, preset: str | None
) -> s.ExpenseBreakdownOut:
    cur = q.expenses_by_category(session, business_id, period.current)
    prev = q.expenses_by_category(session, business_id, period.previous)
    total = sum(cur.values(), ZERO)
    categories = sorted(
        (
            s.ExpenseCategoryOut(
                category=c,
                amount=cur[c],
                previous_amount=prev[c],
                share_pct=safe_ratio(cur[c], total),
                change_pct=percentage_change(cur[c], prev[c]),
            )
            for c in ExpenseCategory
        ),
        key=lambda item: item.amount,
        reverse=True,
    )
    return s.ExpenseBreakdownOut(
        period=period_out(period, preset),
        total=total,
        previous_total=sum(prev.values(), ZERO),
        categories=categories,
    )


# --- Products ------------------------------------------------------------------------------


def build_top_products(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    limit: int,
) -> s.TopProductsOut:
    cur = q.product_sales(session, business_id, period.current)
    prev = q.product_sales(session, business_id, period.previous)
    positions = {
        product.id: (product, qty, level)
        for product, qty, level in q.stock_positions(session, business_id)
    }
    total_revenue = sum((v[1] for v in cur.values()), ZERO)

    ranked = sorted(cur.items(), key=lambda kv: kv[1][1], reverse=True)[:limit]
    products = []
    for product_id, (units, revenue, cogs) in ranked:
        product, qty, level = positions[product_id]
        prev_revenue = prev.get(product_id, (0, ZERO, ZERO))[1]
        products.append(
            s.ProductPerformance(
                product_id=product_id,
                sku=product.sku,
                name=product.name,
                category=product.category,
                unit_of_measure=product.unit_of_measure,
                units_sold=units,
                revenue=revenue,
                previous_revenue=prev_revenue,
                change_pct=percentage_change(revenue, prev_revenue),
                gross_margin_pct=safe_ratio(revenue - cogs, revenue),
                share_pct=safe_ratio(revenue, total_revenue),
                stock_status=stock_status(qty, level),
            )
        )
    return s.TopProductsOut(
        period=period_out(period, preset), total_revenue=total_revenue, products=products
    )


# --- Receivables ---------------------------------------------------------------------------


def build_receivables(
    session: Session, business_id: uuid.UUID, as_of: date, top: int = 5
) -> s.ReceivablesOut:
    summary = summarise_receivables(q.open_invoices(session, business_id, as_of), as_of)
    return s.ReceivablesOut(
        as_of=as_of,
        total_outstanding=summary.total_outstanding,
        current_amount=summary.current_amount,
        current_count=summary.current_count,
        overdue_amount=summary.overdue_amount,
        overdue_count=summary.overdue_count,
        ageing=[
            s.AgeingBucketOut(
                bucket=b,
                amount=summary.buckets[b].amount,
                invoice_count=summary.buckets[b].invoice_count,
            )
            for b in AGEING_BUCKET_ORDER
        ],
        top_overdue_customers=[
            s.CustomerBalanceOut(
                customer_id=c.customer_id,
                customer_name=c.customer_name,
                outstanding=quantize_money(c.outstanding),
                overdue=quantize_money(c.overdue),
                oldest_invoice_age_days=c.oldest_invoice_age_days,
                open_invoice_count=c.open_invoice_count,
            )
            for c in summary.customers
            if c.overdue > 0
        ][:top],
    )


# --- Inventory -----------------------------------------------------------------------------


def build_inventory_health(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    today: date,
) -> s.InventoryHealthOut:
    positions = q.stock_positions(session, business_id)
    on_order = q.units_on_order(session, business_id)
    recent = DateRange(today - timedelta(days=29), today)
    recent_sales = q.product_sales(session, business_id, recent)

    attention: list[s.AttentionItem] = []
    low = out = 0
    for product, qty, level in positions:
        status = stock_status(qty, level)
        if status is StockStatus.IN_STOCK:
            continue
        low += status is StockStatus.LOW_STOCK
        out += status is StockStatus.OUT_OF_STOCK
        avg_daily = recent_sales.get(product.id, (0, ZERO, ZERO))[0] / recent.days
        attention.append(
            s.AttentionItem(
                product_id=product.id,
                sku=product.sku,
                name=product.name,
                quantity_on_hand=qty,
                reorder_level=level,
                unit_of_measure=product.unit_of_measure,
                stock_status=status,
                avg_daily_units_sold=round(avg_daily, 1),
                days_of_cover=round(qty / avg_daily, 1) if avg_daily > 0 else None,
                on_order_quantity=on_order.get(product.id, 0),
            )
        )
    # Most urgent first: out of stock, then the fewest days of cover.
    attention.sort(
        key=lambda a: (
            a.stock_status != StockStatus.OUT_OF_STOCK,
            a.days_of_cover if a.days_of_cover is not None else math.inf,
        )
    )

    granularity = Granularity.WEEKLY if period.current.days >= 14 else Granularity.DAILY
    if period.current.days > 120:
        granularity = Granularity.MONTHLY
    inbound, outbound = q.daily_stock_movement_value(session, business_id, period.current)
    movement = [
        s.StockMovementPoint(
            start=b.current.start,
            end=b.current.end,
            inbound_value=sum_range(inbound, b.current),
            outbound_value=sum_range(outbound, b.current),
        )
        for b in build_buckets(period.current, granularity)
    ]

    return s.InventoryHealthOut(
        period=period_out(period, preset),
        as_of=today,
        total_skus=len(positions),
        total_units=sum(qty for _, qty, _ in positions),
        total_value=inventory_value((qty, p.unit_cost) for p, qty, _ in positions),
        low_stock_count=low,
        out_of_stock_count=out,
        movement_granularity=granularity,
        movement=movement,
        attention_items=attention,
    )


# --- Transactions --------------------------------------------------------------------------


def build_transactions(
    session: Session,
    business_id: uuid.UUID,
    period: ReportingPeriod,
    preset: str | None,
    today: date,
    page: int,
    page_size: int,
    *,
    status: str | None = None,
    search: str | None = None,
) -> s.TransactionsOut:
    total, rows = q.transaction_page(
        session,
        business_id,
        period.current,
        today,
        page,
        page_size,
        status_filter=status,
        search=search,
    )
    summaries = q.sale_item_summaries(session, [row.id for row in rows])
    items = []
    for row in rows:
        top_item, count = summaries.get(row.id, ("—", 0))
        summary = top_item if count <= 1 else f"{top_item} +{count - 1} more"
        items.append(
            s.TransactionOut(
                sale_id=row.id,
                sale_number=row.sale_number,
                sale_date=row.sale_date,
                customer_name=row.name,
                product_summary=summary,
                item_count=count,
                amount=row.total_amount,
                amount_paid=row.amount_paid,
                status=row.status,
            )
        )
    return s.TransactionsOut(
        period=period_out(period, preset),
        meta=PageMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
        items=items,
    )


# --- Alerts --------------------------------------------------------------------------------


def build_alerts(session: Session, business_id: uuid.UUID, today: date) -> s.AlertsOut:
    alerts: list[s.AlertOut] = []
    positions = q.stock_positions(session, business_id)
    out_of_stock = [
        p.name
        for p, qty, level in positions
        if stock_status(qty, level) is StockStatus.OUT_OF_STOCK
    ]
    low_stock = [
        p.name for p, qty, level in positions if stock_status(qty, level) is StockStatus.LOW_STOCK
    ]
    if out_of_stock:
        alerts.append(
            s.AlertOut(
                key="out_of_stock",
                severity="critical",
                title=f"{fmt.pluralise(len(out_of_stock), 'product')} out of stock",
                message=", ".join(out_of_stock[:3])
                + (" and others" if len(out_of_stock) > 3 else ""),
                href="/inventory",
            )
        )
    late_pos = q.overdue_purchase_orders(session, business_id, today)
    if late_pos:
        suppliers = sorted({supplier for _, supplier, _ in late_pos})
        oldest = min(expected for _, _, expected in late_pos)
        alerts.append(
            s.AlertOut(
                key="late_purchase_orders",
                severity="warning",
                title=f"{fmt.pluralise(len(late_pos), 'purchase order')} past expected delivery",
                message=(
                    f"{', '.join(suppliers)} — oldest was expected {(today - oldest).days} days ago"
                ),
                href="/inventory",
            )
        )
    summary = summarise_receivables(q.open_invoices(session, business_id, today), today)
    very_old = summary.buckets[AgeingBucket.DAYS_90_PLUS]
    if very_old.amount > 0:
        alerts.append(
            s.AlertOut(
                key="receivables_90_plus",
                severity="warning",
                title=f"{fmt.format_compact_zmw(very_old.amount)} in invoices older than 90 days",
                message=(
                    f"{fmt.pluralise(very_old.invoice_count, 'invoice')} — "
                    "consider follow-up or provisioning"
                ),
                href="/finance",
            )
        )
    delayed = q.delayed_delivery_count(session, business_id)
    if delayed:
        alerts.append(
            s.AlertOut(
                key="delayed_deliveries",
                severity="warning",
                title=f"{fmt.pluralise(delayed, 'delivery', 'deliveries')} delayed",
                message="Scheduled date has passed without confirmed delivery",
                href="/sales",
            )
        )
    if low_stock:
        alerts.append(
            s.AlertOut(
                key="low_stock",
                severity="info",
                title=f"{fmt.pluralise(len(low_stock), 'product')} at or below reorder level",
                message=", ".join(low_stock[:3]) + (" and others" if len(low_stock) > 3 else ""),
                href="/inventory",
            )
        )
    return s.AlertsOut(as_of=today, alerts=alerts)
