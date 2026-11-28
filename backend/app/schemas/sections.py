"""Response contracts for the Sales, Finance, Inventory and Customers pages."""

import uuid
from datetime import date

from app.domain.metrics import StockStatus
from app.models.enums import CustomerType, DeliveryStatus, ExpenseCategory, PurchaseOrderStatus
from app.schemas.common import ApiModel, Money, PeriodOut
from app.schemas.dashboard import TransactionStatus


class BreakdownRow(ApiModel):
    key: str
    label: str
    revenue: Money
    previous_revenue: Money
    change_pct: float | None
    share_pct: float | None


# --- Sales ---------------------------------------------------------------------------------


class SalesTotals(ApiModel):
    revenue: Money
    previous_revenue: Money
    orders: int
    previous_orders: int
    units: int
    average_order_value: Money
    previous_average_order_value: Money
    cancelled_orders: int


class TopCustomer(ApiModel):
    customer_id: uuid.UUID
    name: str
    customer_type: CustomerType
    revenue: Money
    orders: int
    share_pct: float | None
    change_pct: float | None


class CityDeliveries(ApiModel):
    city: str
    deliveries: int
    late: int
    late_rate_pct: float | None
    average_delay_days: float | None


class DeliveryPerformance(ApiModel):
    """Deliveries scheduled within the period."""

    scheduled: int
    on_time: int
    late: int  # delivered after the scheduled date
    delayed: int  # past the scheduled date, not yet delivered
    failed: int
    pending: int  # scheduled / in transit, not yet due
    on_time_rate_pct: float | None  # on_time / deliveries that were due
    average_delay_days: float | None  # among late deliveries
    by_city: list[CityDeliveries]


class SalesOverviewOut(ApiModel):
    period: PeriodOut
    totals: SalesTotals
    by_category: list[BreakdownRow]
    by_customer_type: list[BreakdownRow]
    by_province: list[BreakdownRow]
    top_customers: list[TopCustomer]
    deliveries: DeliveryPerformance


# --- Finance -------------------------------------------------------------------------------


class ProfitAndLossRow(ApiModel):
    start: date
    end: date
    is_partial: bool
    revenue: Money
    cost_of_goods_sold: Money
    gross_profit: Money
    operating_expenses: Money
    net_profit: Money
    net_margin_pct: float | None


class CashFlowRow(ApiModel):
    start: date
    end: date
    is_partial: bool
    cash_in: Money  # customer payments received
    paid_to_suppliers: Money  # purchase orders paid
    paid_expenses: Money  # operating expenses (assumed paid when incurred)
    net_cash_flow: Money


class SupplierBalance(ApiModel):
    supplier_id: uuid.UUID
    name: str
    outstanding: Money
    overdue: Money
    oldest_days: int
    open_orders: int


class PayablesSummary(ApiModel):
    as_of: date
    outstanding: Money  # received but unpaid
    overdue: Money  # unpaid past the supplier's payment terms
    unpaid_orders: int
    committed: Money  # ordered, not yet received (future payables)
    suppliers: list[SupplierBalance]


class ReceivablesHealth(ApiModel):
    as_of: date
    outstanding: Money
    overdue: Money
    dso_days: float | None  # days sales outstanding, based on the last 90 days


class ExpenseMonthRow(ApiModel):
    start: date
    end: date
    is_partial: bool
    amounts: dict[ExpenseCategory, Money]
    total: Money


class FinanceOverviewOut(ApiModel):
    period: PeriodOut
    profit_and_loss: list[ProfitAndLossRow]
    profit_and_loss_total: ProfitAndLossRow
    cash_flow: list[CashFlowRow]
    receivables: ReceivablesHealth
    payables: PayablesSummary
    expenses_by_month: list[ExpenseMonthRow]


# --- Inventory -----------------------------------------------------------------------------


class StockRow(ApiModel):
    product_id: uuid.UUID
    sku: str
    name: str
    category: str
    unit_of_measure: str
    quantity_on_hand: int
    reorder_level: int
    unit_cost: Money
    value: Money
    avg_daily_units_sold: float
    days_of_cover: float | None
    on_order_quantity: int
    status: StockStatus
    slow_moving: bool  # more than 90 days of cover, or no sales in 30 days


class PurchaseOrderRow(ApiModel):
    purchase_order_id: uuid.UUID
    po_number: str
    supplier_name: str
    order_date: date
    expected_date: date
    received_date: date | None
    paid_date: date | None
    status: PurchaseOrderStatus
    total_amount: Money
    days_late: int  # open: days past expected; received: days after expected (0 = on time)


class SupplierPerformance(ApiModel):
    supplier_id: uuid.UUID
    name: str
    city: str
    lead_time_days: int
    orders_received: int
    on_time_rate_pct: float | None
    average_delay_days: float | None
    spend: Money  # value received in the period
    open_orders: int
    open_value: Money


class InventoryOverviewOut(ApiModel):
    period: PeriodOut
    as_of: date
    total_value: Money
    stock: list[StockRow]
    open_purchase_orders: list[PurchaseOrderRow]
    recent_receipts: list[PurchaseOrderRow]
    suppliers: list[SupplierPerformance]


# --- Customers -----------------------------------------------------------------------------


class CustomerRow(ApiModel):
    customer_id: uuid.UUID
    code: str
    name: str
    customer_type: CustomerType
    city: str
    province: str | None
    revenue: Money
    previous_revenue: Money
    change_pct: float | None
    orders: int
    outstanding: Money
    overdue: Money
    credit_limit: Money
    credit_used_pct: float | None
    average_days_to_pay: float | None  # amount-weighted, payments in the last 365 days
    last_order_date: date | None
    imported: bool
    is_active: bool


class CustomersOut(ApiModel):
    period: PeriodOut
    customers: list[CustomerRow]


class CustomerInvoice(ApiModel):
    invoice_id: uuid.UUID
    invoice_number: str
    issue_date: date
    due_date: date
    total_amount: Money
    amount_paid: Money
    outstanding: Money
    age_days: int
    days_overdue: int


class CustomerOrder(ApiModel):
    sale_id: uuid.UUID
    sale_number: str
    sale_date: date
    amount: Money
    item_count: int
    status: TransactionStatus
    delivery_status: DeliveryStatus | None


class CustomerProduct(ApiModel):
    product_id: uuid.UUID
    name: str
    units: int
    revenue: Money


class MonthlyRevenue(ApiModel):
    month: date  # first day of the month
    revenue: Money
    orders: int


class CustomerProfileOut(ApiModel):
    customer_id: uuid.UUID
    code: str
    name: str
    customer_type: CustomerType
    city: str
    province: str | None
    phone: str | None
    email: str | None
    payment_terms_days: int
    credit_limit: Money
    customer_since: date | None
    imported: bool
    as_of: date
    lifetime_revenue: Money
    revenue_12m: Money
    orders_12m: int
    outstanding: Money
    overdue: Money
    credit_used_pct: float | None
    average_days_to_pay: float | None
    first_order_date: date | None
    last_order_date: date | None
    monthly_revenue: list[MonthlyRevenue]
    open_invoices: list[CustomerInvoice]
    recent_orders: list[CustomerOrder]
    top_products: list[CustomerProduct]
