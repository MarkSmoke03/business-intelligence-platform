"""Response contracts for the Overview dashboard."""

import uuid
from datetime import date
from typing import Literal

from app.domain.metrics import AgeingBucket, Direction, Sentiment, StockStatus
from app.domain.timeseries import Granularity
from app.models.enums import ExpenseCategory
from app.schemas.common import ApiModel, Money, PageMeta, PeriodOut

KpiKey = Literal["revenue", "expenses", "net_profit", "receivables", "inventory_value", "orders"]
KpiFormat = Literal["currency", "count"]


class Kpi(ApiModel):
    key: KpiKey
    label: str
    format: KpiFormat
    value: Money
    previous_value: Money
    change_pct: float | None
    direction: Direction
    sentiment: Sentiment
    context: str
    definition: str  # how the number is calculated (shown in a tooltip)


class KpisOut(ApiModel):
    period: PeriodOut
    kpis: list[Kpi]


class TrendPoint(ApiModel):
    start: date
    end: date
    days: int
    is_partial: bool  # bucket shorter than a full week/month: compare with care
    revenue: Money
    previous_revenue: Money
    orders: int
    previous_orders: int


class RevenueTrendOut(ApiModel):
    period: PeriodOut
    granularity: Granularity
    available_granularities: list[Granularity]
    total_revenue: Money
    previous_total_revenue: Money
    points: list[TrendPoint]


class ExpenseCategoryOut(ApiModel):
    category: ExpenseCategory
    amount: Money
    previous_amount: Money
    share_pct: float | None
    change_pct: float | None


class ExpenseBreakdownOut(ApiModel):
    period: PeriodOut
    total: Money
    previous_total: Money
    categories: list[ExpenseCategoryOut]


class ProductPerformance(ApiModel):
    product_id: uuid.UUID
    sku: str
    name: str
    category: str
    unit_of_measure: str
    units_sold: int
    revenue: Money
    previous_revenue: Money
    change_pct: float | None
    gross_margin_pct: float | None
    share_pct: float | None
    stock_status: StockStatus


class TopProductsOut(ApiModel):
    period: PeriodOut
    total_revenue: Money
    products: list[ProductPerformance]


class AgeingBucketOut(ApiModel):
    bucket: AgeingBucket
    amount: Money
    invoice_count: int


class CustomerBalanceOut(ApiModel):
    customer_id: uuid.UUID
    customer_name: str
    outstanding: Money
    overdue: Money
    oldest_invoice_age_days: int
    open_invoice_count: int


class ReceivablesOut(ApiModel):
    as_of: date
    total_outstanding: Money
    current_amount: Money
    current_count: int
    overdue_amount: Money
    overdue_count: int
    ageing: list[AgeingBucketOut]
    top_overdue_customers: list[CustomerBalanceOut]


class StockMovementPoint(ApiModel):
    start: date
    end: date
    inbound_value: Money  # stock received, at purchase cost
    outbound_value: Money  # stock sold, at cost (cost of goods sold)


class AttentionItem(ApiModel):
    product_id: uuid.UUID
    sku: str
    name: str
    quantity_on_hand: int
    reorder_level: int
    unit_of_measure: str
    stock_status: StockStatus
    avg_daily_units_sold: float
    days_of_cover: float | None
    on_order_quantity: int


class InventoryHealthOut(ApiModel):
    period: PeriodOut
    as_of: date
    total_skus: int
    total_units: int
    total_value: Money
    low_stock_count: int
    out_of_stock_count: int
    movement_granularity: Granularity
    movement: list[StockMovementPoint]
    attention_items: list[AttentionItem]


TransactionStatus = Literal["paid", "partially_paid", "unpaid", "overdue", "cancelled"]


class TransactionOut(ApiModel):
    sale_id: uuid.UUID
    sale_number: str
    sale_date: date
    customer_name: str
    product_summary: str
    item_count: int
    amount: Money
    amount_paid: Money
    status: TransactionStatus


class TransactionsOut(ApiModel):
    period: PeriodOut
    meta: PageMeta
    items: list[TransactionOut]


AlertSeverity = Literal["critical", "warning", "info"]


class AlertOut(ApiModel):
    key: str
    severity: AlertSeverity
    title: str
    message: str
    href: str


class AlertsOut(ApiModel):
    as_of: date
    alerts: list[AlertOut]
