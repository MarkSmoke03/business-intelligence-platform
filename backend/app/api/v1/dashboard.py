"""Overview dashboard endpoints. Each panel has its own endpoint so the UI can load,
fail and retry panels independently."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentBusiness, DbSession, Period, Today
from app.domain.timeseries import Granularity
from app.schemas import dashboard as s
from app.services.analytics import dashboard as svc

router = APIRouter(prefix="/businesses/{business_id}/dashboard", tags=["dashboard"])


@router.get("/kpis", response_model=s.KpisOut, summary="Headline KPIs vs previous period")
def kpis(session: DbSession, business: CurrentBusiness, period: Period, today: Today) -> s.KpisOut:
    return svc.build_kpis(session, business.id, period.period, period.preset, today)


@router.get("/revenue-trend", response_model=s.RevenueTrendOut, summary="Revenue over time")
def revenue_trend(
    session: DbSession,
    business: CurrentBusiness,
    period: Period,
    granularity: Annotated[
        Granularity | None,
        Query(description="Bucket size. Falls back to a sensible default if not allowed."),
    ] = None,
) -> s.RevenueTrendOut:
    return svc.build_revenue_trend(session, business.id, period.period, period.preset, granularity)


@router.get("/expenses", response_model=s.ExpenseBreakdownOut, summary="Expenses by category")
def expenses(
    session: DbSession, business: CurrentBusiness, period: Period
) -> s.ExpenseBreakdownOut:
    return svc.build_expense_breakdown(session, business.id, period.period, period.preset)


@router.get("/top-products", response_model=s.TopProductsOut, summary="Best-selling products")
def top_products(
    session: DbSession,
    business: CurrentBusiness,
    period: Period,
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
) -> s.TopProductsOut:
    return svc.build_top_products(session, business.id, period.period, period.preset, limit)


@router.get("/receivables", response_model=s.ReceivablesOut, summary="Receivables and ageing")
def receivables(session: DbSession, business: CurrentBusiness, period: Period) -> s.ReceivablesOut:
    """Balances as at the end of the selected period."""
    return svc.build_receivables(session, business.id, period.period.current.end)


@router.get("/inventory", response_model=s.InventoryHealthOut, summary="Inventory health")
def inventory(
    session: DbSession, business: CurrentBusiness, period: Period, today: Today
) -> s.InventoryHealthOut:
    """Stock levels are the current position; stock movement covers the selected period."""
    return svc.build_inventory_health(session, business.id, period.period, period.preset, today)


@router.get("/transactions", response_model=s.TransactionsOut, summary="Recent sales")
def transactions(
    session: DbSession,
    business: CurrentBusiness,
    period: Period,
    today: Today,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
    status: Annotated[s.TransactionStatus | None, Query(description="Payment status")] = None,
    q: Annotated[str | None, Query(max_length=100, description="Sale number or customer")] = None,
) -> s.TransactionsOut:
    return svc.build_transactions(
        session,
        business.id,
        period.period,
        period.preset,
        today,
        page,
        page_size,
        status=status,
        search=q,
    )


@router.get("/alerts", response_model=s.AlertsOut, summary="Operational alerts")
def alerts(session: DbSession, business: CurrentBusiness, today: Today) -> s.AlertsOut:
    return svc.build_alerts(session, business.id, today)
