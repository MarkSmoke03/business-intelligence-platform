"""Endpoints behind the Sales, Finance, Inventory and Customers pages."""

import uuid

from fastapi import APIRouter

from app.api.deps import CurrentBusiness, DbSession, Period, Today
from app.schemas import sections as s
from app.services.analytics.customers import build_customer_profile, build_customers
from app.services.analytics.finance import build_finance_overview
from app.services.analytics.inventory import build_inventory_overview
from app.services.analytics.sales import build_sales_overview

router = APIRouter(prefix="/businesses/{business_id}")


@router.get(
    "/sales/overview", response_model=s.SalesOverviewOut, tags=["sales"], summary="Sales analysis"
)
def sales_overview(
    session: DbSession, business: CurrentBusiness, period: Period
) -> s.SalesOverviewOut:
    """Revenue by category, customer type and province; top customers; delivery performance
    for deliveries scheduled in the period."""
    return build_sales_overview(session, business.id, period.period, period.preset)


@router.get(
    "/finance/overview", response_model=s.FinanceOverviewOut, tags=["finance"], summary="Finance"
)
def finance_overview(
    session: DbSession, business: CurrentBusiness, period: Period
) -> s.FinanceOverviewOut:
    """Monthly P&L and cash flow for the period; receivables and payables at its end."""
    return build_finance_overview(session, business.id, period.period, period.preset)


@router.get(
    "/inventory/overview",
    response_model=s.InventoryOverviewOut,
    tags=["inventory"],
    summary="Inventory",
)
def inventory_overview(
    session: DbSession, business: CurrentBusiness, period: Period, today: Today
) -> s.InventoryOverviewOut:
    """Current stock for every SKU, open and recent purchase orders, and supplier performance
    (orders received in the period)."""
    return build_inventory_overview(session, business.id, period.period, period.preset, today)


@router.get(
    "/customers", response_model=s.CustomersOut, tags=["customers"], summary="Customer list"
)
def customers(
    session: DbSession, business: CurrentBusiness, period: Period, today: Today
) -> s.CustomersOut:
    """Revenue for the period; balances and payment behaviour as of today."""
    return build_customers(session, business.id, period.period, period.preset, today)


@router.get(
    "/customers/{customer_id}",
    response_model=s.CustomerProfileOut,
    tags=["customers"],
    summary="Customer profile",
)
def customer_profile(
    session: DbSession, business: CurrentBusiness, customer_id: uuid.UUID, today: Today
) -> s.CustomerProfileOut:
    return build_customer_profile(session, business.id, customer_id, today)
