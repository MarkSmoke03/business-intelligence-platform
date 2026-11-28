"""Invariants of the demo-data simulation (no database needed)."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

import pytest

from app.models.enums import DeliveryStatus, PurchaseOrderStatus, SaleStatus
from app.seed.simulation import DemoSimulation, SimulationResult

ANCHOR = date(2026, 6, 30)


@pytest.fixture(scope="module")
def result() -> SimulationResult:
    return DemoSimulation(ANCHOR, seed=7, history_days=200).run()


def test_deterministic() -> None:
    a = DemoSimulation(ANCHOR, seed=7, history_days=60).run()
    b = DemoSimulation(ANCHOR, seed=7, history_days=60).run()
    assert a.sales == b.sales
    assert a.payments == b.payments
    assert a.expenses == b.expenses


def test_nothing_dated_after_anchor(result: SimulationResult) -> None:
    assert max(s["sale_date"] for s in result.sales) <= ANCHOR
    assert max(p["payment_date"] for p in result.payments) <= ANCHOR
    assert max(e["expense_date"] for e in result.expenses) <= ANCHOR


def test_sale_totals_equal_sum_of_lines(result: SimulationResult) -> None:
    lines: dict = defaultdict(Decimal)
    for item in result.sale_items:
        assert item["line_total"] == item["unit_price"] * item["quantity"]
        lines[item["sale_id"]] += item["line_total"]
    for sale in result.sales:
        assert sale["total_amount"] == lines[sale["id"]]


def test_payments_never_exceed_invoice(result: SimulationResult) -> None:
    paid: dict = defaultdict(Decimal)
    for p in result.payments:
        paid[p["invoice_id"]] += p["amount"]
    for inv in result.invoices:
        assert paid[inv["id"]] <= inv["total_amount"]


def test_cancelled_sales_are_not_invoiced(result: SimulationResult) -> None:
    cancelled = {s["id"] for s in result.sales if s["status"] == SaleStatus.CANCELLED}
    assert cancelled, "expected some cancellations"
    assert not cancelled & {i["sale_id"] for i in result.invoices}


def test_stock_reconciles_with_movements(result: SimulationResult) -> None:
    """Closing stock is never negative, and is consistent with receipts and sales."""
    completed = {s["id"] for s in result.sales if s["status"] == SaleStatus.COMPLETED}
    received_po = {
        po["id"] for po in result.purchase_orders if po["status"] == PurchaseOrderStatus.RECEIVED
    }
    sold: dict = defaultdict(int)
    for item in result.sale_items:
        if item["sale_id"] in completed:
            sold[item["product_id"]] += item["quantity"]
    received: dict = defaultdict(int)
    for item in result.purchase_order_items:
        if item["purchase_order_id"] in received_po:
            received[item["product_id"]] += item["quantity"]
    for inv in result.inventory_items:
        assert inv["quantity_on_hand"] >= 0
        opening = inv["quantity_on_hand"] - received[inv["product_id"]] + sold[inv["product_id"]]
        assert opening >= 0


def test_delivery_dates_consistent(result: SimulationResult) -> None:
    for d in result.deliveries:
        if d["status"] == DeliveryStatus.DELIVERED:
            assert d["delivered_date"] is not None and d["delivered_date"] >= d["scheduled_date"]
        else:
            assert d["delivered_date"] is None
