"""Sales, Finance, Inventory and Customers endpoints against a hand-computed dataset.

Uses the dataset from test_dashboard_metrics (see its docstring) plus:
  Deliveries:  D1 S1 sched 06 Mar, delivered 06 Mar (on time, Lusaka)
               D2 S2 sched 21 Mar, delivered 24 Mar (3 days late, Ndola)
               D3 S1 sched 28 Mar, still undelivered -> delayed (Ndola)
               D4 S2 sched 30 Mar, in transit -> pending
               D5 S4 sched 11 Feb (outside the period)
  PO-1 (received 15 Mar, 300) paid 25 Mar.
  PO-2 received 20 Feb (expected 18 Feb), 120, unpaid -> payable, overdue (30-day terms).
  PO-3 ordered 28 Mar, 75, not received -> committed / open order.

  Expected (period 1-31 Mar, today 31 Mar):
  deliveries: due = D1,D2,D3 -> on-time 1/3 = 33.3%; late avg 3.0 days; Ndola 2/2 late
  cash flow:  in 100 + 60 = 160; suppliers 300; expenses 80; net -220
  DSO:        receivables 810 / revenue(1 Jan-31 Mar) 860 x 90 = 84.8 days
  payables:   outstanding 120 (overdue 120), committed 75
  days to pay (Alpha): (100x5 + 90x10) / 190 = 7.4
"""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Business, Customer, Delivery, PurchaseOrder, Sale, Supplier
from app.models.enums import CustomerType, DeliveryStatus, PurchaseOrderStatus
from tests.conftest import make_client, truncate_all
from tests.integration.test_dashboard_metrics import PARAMS, TODAY, build_dataset

pytestmark = pytest.mark.integration


def _extend(session: Session, business_id: uuid.UUID) -> None:
    sales = {s.sale_number: s for s in session.scalars(select(Sale))}
    supplier = session.scalars(select(Supplier)).one()
    po1 = session.scalars(select(PurchaseOrder)).one()
    po1.paid_date = date(2026, 3, 25)

    def delivery(
        n: int,
        sale: str,
        city: str,
        scheduled: date,
        status: DeliveryStatus,
        delivered: date | None,
    ) -> Delivery:
        return Delivery(
            business_id=business_id,
            sale_id=sales[sale].id,
            delivery_number=f"D{n}",
            destination_city=city,
            scheduled_date=scheduled,
            delivered_date=delivered,
            status=status,
        )

    session.add_all(
        [
            delivery(
                1, "SO-1", "Lusaka", date(2026, 3, 6), DeliveryStatus.DELIVERED, date(2026, 3, 6)
            ),
            delivery(
                2, "SO-2", "Ndola", date(2026, 3, 21), DeliveryStatus.DELIVERED, date(2026, 3, 24)
            ),
            delivery(3, "SO-1", "Ndola", date(2026, 3, 28), DeliveryStatus.DELAYED, None),
            delivery(4, "SO-2", "Ndola", date(2026, 3, 30), DeliveryStatus.IN_TRANSIT, None),
            delivery(
                5, "SO-4", "Lusaka", date(2026, 2, 11), DeliveryStatus.DELIVERED, date(2026, 2, 11)
            ),
            PurchaseOrder(
                business_id=business_id,
                supplier_id=supplier.id,
                po_number="PO-2",
                order_date=date(2026, 2, 10),
                expected_date=date(2026, 2, 18),
                received_date=date(2026, 2, 20),
                status=PurchaseOrderStatus.RECEIVED,
                total_amount=Decimal("120"),
            ),
            PurchaseOrder(
                business_id=business_id,
                supplier_id=supplier.id,
                po_number="PO-3",
                order_date=date(2026, 3, 28),
                expected_date=date(2026, 4, 5),
                status=PurchaseOrderStatus.ORDERED,
                total_amount=Decimal("75"),
            ),
        ]
    )
    session.commit()


@pytest.fixture(scope="module")
def dataset(session_factory: sessionmaker[Session], test_engine: Any) -> str:
    truncate_all(test_engine)
    with session_factory() as session:
        business_id = build_dataset(session)
        _extend(session, business_id)
    return f"/api/v1/businesses/{business_id}"


@pytest.fixture
def http(dataset: str, session_factory: sessionmaker[Session]) -> tuple[TestClient, str]:
    return make_client(session_factory, today=TODAY), dataset


def test_sales_overview(http: tuple[TestClient, str]) -> None:
    client, base = http
    body = client.get(f"{base}/sales/overview", params=PARAMS).json()
    t = body["totals"]
    assert (t["revenue"], t["orders"], t["units"], t["cancelled_orders"]) == ("470.00", 2, 16, 1)
    assert (t["average_order_value"], t["previous_average_order_value"]) == ("235.00", "390.00")

    categories = {r["label"]: r for r in body["by_category"]}
    assert (categories["Groceries"]["revenue"], categories["Groceries"]["change_pct"]) == (
        "260.00",
        -33.3,
    )
    assert (categories["Staples"]["revenue"], categories["Staples"]["change_pct"]) == (
        "210.00",
        None,
    )
    assert [r["label"] for r in body["by_category"]] == ["Groceries", "Staples"]
    types = {r["key"]: r for r in body["by_customer_type"]}
    assert (
        types["wholesale"]["label"],
        types["wholesale"]["share_pct"],
        types["wholesale"]["change_pct"],
    ) == ("Wholesale", 87.2, 5.1)
    assert [r["label"] for r in body["by_province"]] == [
        "Unknown"
    ]  # test customers have no province

    top = body["top_customers"]
    assert [(c["name"], c["revenue"], c["orders"]) for c in top] == [
        ("Alpha Stores", "410.00", 1),
        ("Beta Mart", "60.00", 1),
    ]

    d = body["deliveries"]
    assert (d["scheduled"], d["on_time"], d["late"], d["delayed"], d["failed"], d["pending"]) == (
        4,
        1,
        1,
        1,
        0,
        1,
    )
    assert (d["on_time_rate_pct"], d["average_delay_days"]) == (33.3, 3.0)
    assert d["by_city"][0] == {
        "city": "Ndola",
        "deliveries": 2,
        "late": 2,
        "late_rate_pct": 100.0,
        "average_delay_days": 3.0,
    }


def test_finance_overview(http: tuple[TestClient, str]) -> None:
    client, base = http
    body = client.get(f"{base}/finance/overview", params=PARAMS).json()
    [march] = body["profit_and_loss"]
    assert march["is_partial"] is False
    assert (march["revenue"], march["cost_of_goods_sold"], march["gross_profit"]) == (
        "470.00",
        "340.00",
        "130.00",
    )
    assert (march["operating_expenses"], march["net_profit"], march["net_margin_pct"]) == (
        "80.00",
        "50.00",
        10.6,
    )
    assert body["profit_and_loss_total"]["net_profit"] == "50.00"

    [cash] = body["cash_flow"]
    assert (
        cash["cash_in"],
        cash["paid_to_suppliers"],
        cash["paid_expenses"],
        cash["net_cash_flow"],
    ) == (
        "160.00",
        "300.00",
        "80.00",
        "-220.00",
    )
    assert body["receivables"] == {
        "as_of": "2026-03-31",
        "outstanding": "810.00",
        "overdue": "500.00",
        "dso_days": 84.8,
    }

    p = body["payables"]
    assert (p["outstanding"], p["overdue"], p["unpaid_orders"], p["committed"]) == (
        "120.00",
        "120.00",
        1,
        "75.00",
    )
    assert p["suppliers"][0]["oldest_days"] == 39  # 20 Feb -> 31 Mar

    [expenses] = body["expenses_by_month"]
    assert (expenses["amounts"]["rent"], expenses["amounts"]["transport"], expenses["total"]) == (
        "50.00",
        "30.00",
        "80.00",
    )


def test_payables_as_of_earlier_date(http: tuple[TestClient, str]) -> None:
    client, base = http
    # On 20 Mar: PO-1 received (15 Mar) but not yet paid (25 Mar) -> owed 300. PO-2 owed 120 but
    # not yet overdue (20 Feb + 30 days = 22 Mar). PO-3 not ordered yet -> nothing committed.
    body = client.get(
        f"{base}/finance/overview", params={"start_date": "2026-03-01", "end_date": "2026-03-20"}
    ).json()
    p = body["payables"]
    assert (p["outstanding"], p["overdue"], p["committed"]) == ("420.00", "0.00", "0.00")


def test_inventory_overview(http: tuple[TestClient, str]) -> None:
    client, base = http
    body = client.get(f"{base}/inventory/overview", params=PARAMS).json()
    assert body["total_value"] == "800.00"
    stock = {r["sku"]: r for r in body["stock"]}
    assert [r["sku"] for r in body["stock"]] == ["P1", "P2", "P3"]  # by value
    assert (
        stock["P1"]["avg_daily_units_sold"],
        stock["P1"]["days_of_cover"],
        stock["P1"]["slow_moving"],
    ) == (0.5, 107.1, True)
    assert (stock["P2"]["days_of_cover"], stock["P2"]["slow_moving"], stock["P2"]["status"]) == (
        45.0,
        False,
        "low_stock",
    )
    assert (stock["P3"]["status"], stock["P3"]["slow_moving"]) == ("out_of_stock", False)

    assert [p["po_number"] for p in body["open_purchase_orders"]] == ["PO-3"]
    receipts = {r["po_number"]: r for r in body["recent_receipts"]}
    assert (receipts["PO-1"]["days_late"], receipts["PO-2"]["days_late"]) == (0, 2)
    [supplier] = body["suppliers"]
    assert (supplier["orders_received"], supplier["on_time_rate_pct"], supplier["spend"]) == (
        1,
        100.0,
        "300.00",
    )
    assert (supplier["open_orders"], supplier["open_value"]) == (1, "75.00")


def test_customer_list(http: tuple[TestClient, str]) -> None:
    client, base = http
    rows = client.get(f"{base}/customers", params=PARAMS).json()["customers"]
    assert [r["code"] for r in rows] == ["A", "B"]
    alpha, beta = rows
    assert (alpha["revenue"], alpha["change_pct"], alpha["orders"]) == ("410.00", 5.1, 1)
    assert (alpha["outstanding"], alpha["overdue"], alpha["credit_used_pct"]) == (
        "810.00",
        "500.00",
        None,
    )
    assert (alpha["average_days_to_pay"], alpha["last_order_date"]) == (7.4, "2026-03-05")
    assert (beta["outstanding"], beta["average_days_to_pay"], beta["last_order_date"]) == (
        "0.00",
        0.0,
        "2026-03-20",
    )


def test_customer_profile(
    http: tuple[TestClient, str], session_factory: sessionmaker[Session]
) -> None:
    client, base = http
    with session_factory() as s:
        alpha = s.scalars(select(Customer).where(Customer.code == "A")).one()
    p = client.get(f"{base}/customers/{alpha.id}").json()
    assert (p["lifetime_revenue"], p["revenue_12m"], p["orders_12m"]) == ("1000.00", "1000.00", 3)
    assert (p["outstanding"], p["overdue"], p["average_days_to_pay"]) == ("810.00", "500.00", 7.4)
    assert (p["first_order_date"], p["last_order_date"]) == ("2025-12-01", "2026-03-05")
    months = {m["month"]: m["revenue"] for m in p["monthly_revenue"]}
    assert len(months) == 12 and min(months) == "2025-04-01"
    assert (
        months["2025-12-01"],
        months["2026-02-01"],
        months["2026-03-01"],
        months["2026-01-01"],
    ) == (
        "200.00",
        "390.00",
        "410.00",
        "0.00",
    )
    assert [
        (i["invoice_number"], i["days_overdue"], i["age_days"]) for i in p["open_invoices"]
    ] == [
        ("INV-5", 90, 120),
        ("INV-4", 19, 49),
        ("INV-1", 0, 26),
    ]
    assert [(o["sale_number"], o["status"], o["delivery_status"]) for o in p["recent_orders"]] == [
        ("SO-1", "partially_paid", "delayed"),  # latest of its two deliveries
        ("SO-4", "partially_paid", "delivered"),
        ("SO-5", "overdue", None),
    ]
    assert [(x["name"], x["units"], x["revenue"]) for x in p["top_products"]] == [
        ("Product Two", 5, "650.00"),
        ("Product One", 30, "350.00"),
    ]


def test_customer_profile_is_tenant_scoped(
    http: tuple[TestClient, str], session_factory: sessionmaker[Session]
) -> None:
    client, base = http
    assert client.get(f"{base}/customers/{uuid.uuid4()}").status_code == 404
    with session_factory() as s:
        other = Business(
            name="Other", slug=f"other-{uuid.uuid4().hex[:6]}", industry="Retail", city="Kitwe"
        )
        s.add(other)
        s.flush()
        stranger = Customer(
            business_id=other.id,
            code="X",
            name="Stranger",
            customer_type=CustomerType.RETAIL,
            city="Kitwe",
        )
        s.add(stranger)
        s.commit()
        stranger_id = stranger.id
    assert client.get(f"{base}/customers/{stranger_id}").status_code == 404


def test_transaction_filters(http: tuple[TestClient, str]) -> None:
    client, base = http
    paid = client.get(f"{base}/dashboard/transactions", params={**PARAMS, "status": "paid"}).json()
    assert [t["sale_number"] for t in paid["items"]] == ["SO-2"]
    assert paid["meta"]["total_items"] == 1
    search = client.get(f"{base}/dashboard/transactions", params={**PARAMS, "q": "alpha"}).json()
    assert [t["sale_number"] for t in search["items"]] == ["SO-1"]
    by_number = client.get(f"{base}/dashboard/transactions", params={**PARAMS, "q": "so-3"}).json()
    assert [t["status"] for t in by_number["items"]] == ["cancelled"]
    assert (
        client.get(f"{base}/dashboard/transactions", params={"status": "bogus"}).status_code == 422
    )
