"""End-to-end checks of every dashboard metric against a small, hand-computed dataset.

Period under test: 1–31 March 2026 (31 days); previous period: 29 Jan – 28 Feb 2026.
"Today" is fixed at 31 March 2026.

                         current (Mar)              previous (29 Jan–28 Feb)
  Revenue                S1 410 + S2 60 = 470       S4 390
  (S3 130 is cancelled and must be ignored)
  COGS                   300 + 40 = 340             300
  Operating expenses     rent 50 + transport 30     rent 50
  Net profit             470 − 340 − 80 = 50        390 − 300 − 50 = 40
  Orders                 2                          1

  Receivables at 31 Mar: I1 410−100=310 (current, 26d) + I4 390−90=300 (overdue, 49d)
                         + I5 200 (overdue, 120d)  = 810
  Receivables at 28 Feb: I4 300 + I5 200 = 500

  Stock now: P1 50×10 + P2 3×100 + P3 0×40 = 800
  Stock at 28 Feb: P1 50−30 received+14 sold = 34 → 340; P2 3+2 sold = 5 → 500; total 840
"""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    Business,
    Customer,
    Expense,
    InventoryItem,
    Invoice,
    Payment,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    Sale,
    SaleItem,
    Supplier,
    User,
)
from app.models.enums import (
    CustomerType,
    ExpenseCategory,
    InvoiceStatus,
    PaymentMethod,
    PurchaseOrderStatus,
    SaleStatus,
    UserRole,
)
from tests.conftest import make_client, truncate_all

pytestmark = pytest.mark.integration

TODAY = date(2026, 3, 31)
PARAMS = {"start_date": "2026-03-01", "end_date": "2026-03-31"}
D = Decimal


def build_dataset(session: Session) -> uuid.UUID:
    biz = Business(name="Test Traders", slug="test-traders", industry="Retail", city="Lusaka")
    session.add(biz)
    session.flush()
    session.add(
        User(
            business_id=biz.id,
            email="owner@test.example",
            full_name="Test Owner",
            role=UserRole.OWNER,
        )
    )
    supplier = Supplier(business_id=biz.id, code="S1", name="Supplier One", city="Lusaka")
    alpha = Customer(
        business_id=biz.id,
        code="A",
        name="Alpha Stores",
        customer_type=CustomerType.WHOLESALE,
        city="Lusaka",
        payment_terms_days=30,
    )
    beta = Customer(
        business_id=biz.id,
        code="B",
        name="Beta Mart",
        customer_type=CustomerType.RETAIL,
        city="Lusaka",
        payment_terms_days=0,
    )
    p1 = Product(
        business_id=biz.id,
        sku="P1",
        name="Product One",
        category="Staples",
        unit_of_measure="bag",
        unit_cost=D("10"),
        unit_price=D("15"),
    )
    p2 = Product(
        business_id=biz.id,
        sku="P2",
        name="Product Two",
        category="Groceries",
        unit_of_measure="carton",
        unit_cost=D("100"),
        unit_price=D("130"),
    )
    p3 = Product(
        business_id=biz.id,
        sku="P3",
        name="Product Three",
        category="Household",
        unit_of_measure="box",
        unit_cost=D("40"),
        unit_price=D("55"),
    )
    session.add_all([supplier, alpha, beta, p1, p2, p3])
    session.flush()
    session.add_all(
        [
            InventoryItem(
                business_id=biz.id,
                product_id=p1.id,
                location="Main",
                quantity_on_hand=50,
                reorder_level=20,
                reorder_quantity=60,
            ),
            InventoryItem(
                business_id=biz.id,
                product_id=p2.id,
                location="Main",
                quantity_on_hand=3,
                reorder_level=5,
                reorder_quantity=10,
            ),
            InventoryItem(
                business_id=biz.id,
                product_id=p3.id,
                location="Main",
                quantity_on_hand=0,
                reorder_level=10,
                reorder_quantity=20,
            ),
        ]
    )

    def sale(
        number: str,
        customer: Customer,
        day: date,
        lines: list[tuple[Product, int, str, str]],
        status: SaleStatus = SaleStatus.COMPLETED,
    ) -> Sale:
        items = [
            SaleItem(
                product_id=p.id,
                quantity=q,
                unit_price=D(price),
                unit_cost=D(cost),
                line_total=D(price) * q,
            )
            for p, q, price, cost in lines
        ]
        s = Sale(
            business_id=biz.id,
            customer_id=customer.id,
            sale_number=number,
            sale_date=day,
            status=status,
            total_amount=sum((i.line_total for i in items), D("0")),
            items=items,
        )
        session.add(s)
        return s

    s1 = sale("SO-1", alpha, date(2026, 3, 5), [(p1, 10, "15", "10"), (p2, 2, "130", "100")])
    s2 = sale("SO-2", beta, date(2026, 3, 20), [(p1, 4, "15", "10")])
    sale("SO-3", beta, date(2026, 3, 25), [(p2, 1, "130", "100")], SaleStatus.CANCELLED)
    s4 = sale("SO-4", alpha, date(2026, 2, 10), [(p2, 3, "130", "100")])
    s5 = sale("SO-5", alpha, date(2025, 12, 1), [(p1, 20, "10", "10")])
    session.flush()

    def invoice(number: str, s: Sale, customer: Customer, due: date) -> Invoice:
        inv = Invoice(
            business_id=biz.id,
            sale_id=s.id,
            customer_id=customer.id,
            invoice_number=number,
            issue_date=s.sale_date,
            due_date=due,
            total_amount=s.total_amount,
            status=InvoiceStatus.ISSUED,
        )
        session.add(inv)
        return inv

    i1 = invoice("INV-1", s1, alpha, date(2026, 4, 4))
    i2 = invoice("INV-2", s2, beta, date(2026, 3, 20))
    i4 = invoice("INV-4", s4, alpha, date(2026, 3, 12))
    invoice("INV-5", s5, alpha, date(2025, 12, 31))
    session.flush()
    session.add_all(
        [
            Payment(
                business_id=biz.id,
                invoice_id=i1.id,
                payment_date=date(2026, 3, 10),
                amount=D("100"),
                method=PaymentMethod.BANK_TRANSFER,
            ),
            Payment(
                business_id=biz.id,
                invoice_id=i2.id,
                payment_date=date(2026, 3, 20),
                amount=D("60"),
                method=PaymentMethod.CASH,
            ),
            Payment(
                business_id=biz.id,
                invoice_id=i4.id,
                payment_date=date(2026, 2, 20),
                amount=D("90"),
                method=PaymentMethod.MOBILE_MONEY,
            ),
        ]
    )
    po = PurchaseOrder(
        business_id=biz.id,
        supplier_id=supplier.id,
        po_number="PO-1",
        order_date=date(2026, 3, 10),
        expected_date=date(2026, 3, 15),
        received_date=date(2026, 3, 15),
        status=PurchaseOrderStatus.RECEIVED,
        total_amount=D("300"),
        items=[
            PurchaseOrderItem(product_id=p1.id, quantity=30, unit_cost=D("10"), line_total=D("300"))
        ],
    )
    session.add(po)
    session.add_all(
        [
            Expense(
                business_id=biz.id,
                category=ExpenseCategory.RENT,
                description="Rent Mar",
                amount=D("50"),
                expense_date=date(2026, 3, 1),
                payment_method=PaymentMethod.BANK_TRANSFER,
            ),
            Expense(
                business_id=biz.id,
                category=ExpenseCategory.TRANSPORT,
                description="Fuel",
                amount=D("30"),
                expense_date=date(2026, 3, 2),
                payment_method=PaymentMethod.CASH,
            ),
            Expense(
                business_id=biz.id,
                category=ExpenseCategory.RENT,
                description="Rent Feb",
                amount=D("50"),
                expense_date=date(2026, 2, 1),
                payment_method=PaymentMethod.BANK_TRANSFER,
            ),
            # Outside both periods: must not be counted.
            Expense(
                business_id=biz.id,
                category=ExpenseCategory.MARKETING,
                description="Old campaign",
                amount=D("999"),
                expense_date=date(2026, 1, 15),
                payment_method=PaymentMethod.CASH,
            ),
        ]
    )
    session.commit()
    return biz.id


@pytest.fixture(scope="module")
def api(session_factory: sessionmaker[Session], test_engine: Any) -> tuple[TestClient, str]:
    truncate_all(test_engine)
    with session_factory() as session:
        business_id = build_dataset(session)
    return make_client(session_factory, today=TODAY), f"/api/v1/businesses/{business_id}/dashboard"


@pytest.fixture
def client(
    api: tuple[TestClient, str], session_factory: sessionmaker[Session]
) -> tuple[TestClient, str]:
    # Overrides are cleared after every test; re-apply them.
    return make_client(session_factory, today=TODAY), api[1]


def test_kpis(client: tuple[TestClient, str]) -> None:
    http, base = client
    body = http.get(f"{base}/kpis", params=PARAMS).json()
    assert body["period"]["previous"] == {"start": "2026-01-29", "end": "2026-02-28", "days": 31}
    k = {kpi["key"]: kpi for kpi in body["kpis"]}

    assert (k["revenue"]["value"], k["revenue"]["previous_value"], k["revenue"]["change_pct"]) == (
        "470.00",
        "390.00",
        20.5,
    )
    assert (
        k["expenses"]["value"],
        k["expenses"]["previous_value"],
        k["expenses"]["change_pct"],
    ) == ("80.00", "50.00", 60.0)
    assert k["expenses"]["sentiment"] == "negative"  # expenses rising is bad
    assert (
        k["net_profit"]["value"],
        k["net_profit"]["previous_value"],
        k["net_profit"]["change_pct"],
    ) == ("50.00", "40.00", 25.0)
    assert k["net_profit"]["context"] == "Net margin 10.6% vs 10.3%"
    assert (
        k["receivables"]["value"],
        k["receivables"]["previous_value"],
        k["receivables"]["change_pct"],
    ) == ("810.00", "500.00", 62.0)
    assert k["receivables"]["context"] == "K 500 overdue across 1 customer"
    assert (
        k["inventory_value"]["value"],
        k["inventory_value"]["previous_value"],
        k["inventory_value"]["change_pct"],
    ) == ("800.00", "840.00", -4.8)
    assert k["inventory_value"]["context"] == "1 SKU low, 1 out of stock"
    assert (k["orders"]["value"], k["orders"]["previous_value"], k["orders"]["change_pct"]) == (
        "2.00",
        "1.00",
        100.0,
    )
    assert k["expenses"]["context"].startswith("Transport")


def test_revenue_trend_aligns_previous_period(client: tuple[TestClient, str]) -> None:
    http, base = client
    body = http.get(f"{base}/revenue-trend", params={**PARAMS, "granularity": "daily"}).json()
    points = {p["start"]: p for p in body["points"]}
    assert len(points) == 31
    assert points["2026-03-05"]["revenue"] == "410.00"
    # 10 Feb (previous period) lines up with 13 Mar: same offset from each period's start.
    assert points["2026-03-13"]["previous_revenue"] == "390.00"
    assert (body["total_revenue"], body["previous_total_revenue"]) == ("470.00", "390.00")

    weekly = http.get(f"{base}/revenue-trend", params={**PARAMS, "granularity": "weekly"}).json()
    assert weekly["granularity"] == "weekly"
    assert sum(Decimal(p["revenue"]) for p in weekly["points"]) == Decimal("470.00")

    # Monthly is not offered for a 31-day range, so the API falls back to the default.
    fallback = http.get(f"{base}/revenue-trend", params={**PARAMS, "granularity": "monthly"}).json()
    assert fallback["granularity"] == "daily"


def test_expense_breakdown(client: tuple[TestClient, str]) -> None:
    http, base = client
    body = http.get(f"{base}/expenses", params=PARAMS).json()
    cats = {c["category"]: c for c in body["categories"]}
    assert len(cats) == 7  # every category is always present
    assert (body["total"], body["previous_total"]) == ("80.00", "50.00")
    assert (cats["rent"]["amount"], cats["rent"]["share_pct"], cats["rent"]["change_pct"]) == (
        "50.00",
        62.5,
        0.0,
    )
    assert (cats["transport"]["amount"], cats["transport"]["change_pct"]) == ("30.00", None)
    assert cats["marketing"]["amount"] == "0.00"


def test_top_products(client: tuple[TestClient, str]) -> None:
    http, base = client
    products = http.get(f"{base}/top-products", params=PARAMS).json()["products"]
    assert [p["sku"] for p in products] == ["P2", "P1"]
    p2, p1 = products
    assert (
        p2["revenue"],
        p2["units_sold"],
        p2["share_pct"],
        p2["gross_margin_pct"],
        p2["change_pct"],
    ) == ("260.00", 2, 55.3, 23.1, -33.3)
    assert p2["stock_status"] == "low_stock"
    assert (p1["revenue"], p1["units_sold"], p1["change_pct"], p1["gross_margin_pct"]) == (
        "210.00",
        14,
        None,
        33.3,
    )


def test_receivables_ageing(client: tuple[TestClient, str]) -> None:
    http, base = client
    body = http.get(f"{base}/receivables", params=PARAMS).json()
    assert body["as_of"] == "2026-03-31"
    assert body["total_outstanding"] == "810.00"
    assert (body["current_amount"], body["current_count"]) == ("310.00", 1)
    assert (body["overdue_amount"], body["overdue_count"]) == ("500.00", 2)
    assert {b["bucket"]: b["amount"] for b in body["ageing"]} == {
        "0-30": "310.00",
        "31-60": "300.00",
        "61-90": "0.00",
        "90+": "200.00",
    }
    [alpha] = body["top_overdue_customers"]
    assert (alpha["customer_name"], alpha["overdue"], alpha["oldest_invoice_age_days"]) == (
        "Alpha Stores",
        "500.00",
        120,
    )


def test_inventory_health(client: tuple[TestClient, str]) -> None:
    http, base = client
    body = http.get(f"{base}/inventory", params=PARAMS).json()
    assert (body["total_skus"], body["total_units"], body["total_value"]) == (3, 53, "800.00")
    assert (body["low_stock_count"], body["out_of_stock_count"]) == (1, 1)
    assert [a["sku"] for a in body["attention_items"]] == ["P3", "P2"]  # out of stock first
    assert sum(Decimal(m["inbound_value"]) for m in body["movement"]) == Decimal("300.00")
    assert sum(Decimal(m["outbound_value"]) for m in body["movement"]) == Decimal("340.00")


def test_transactions_status_and_pagination(client: tuple[TestClient, str]) -> None:
    http, base = client
    body = http.get(f"{base}/transactions", params={**PARAMS, "page_size": 2}).json()
    assert body["meta"] == {"page": 1, "page_size": 2, "total_items": 3, "total_pages": 2}
    assert [(t["sale_number"], t["status"]) for t in body["items"]] == [
        ("SO-3", "cancelled"),
        ("SO-2", "paid"),
    ]
    page2 = http.get(f"{base}/transactions", params={**PARAMS, "page_size": 2, "page": 2}).json()
    [s1] = page2["items"]
    assert (s1["sale_number"], s1["status"], s1["amount_paid"]) == (
        "SO-1",
        "partially_paid",
        "100.00",
    )
    assert s1["product_summary"] == "Product Two +1 more"  # largest line by value first


def test_alerts(client: tuple[TestClient, str]) -> None:
    http, base = client
    keys = [a["key"] for a in http.get(f"{base}/alerts").json()["alerts"]]
    assert keys == ["out_of_stock", "receivables_90_plus", "low_stock"]


def test_period_validation(client: tuple[TestClient, str]) -> None:
    http, base = client
    assert http.get(f"{base}/kpis", params={"start_date": "2026-03-01"}).status_code == 422
    bad = http.get(f"{base}/kpis", params={"start_date": "2026-03-02", "end_date": "2026-03-01"})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "unprocessable"
    assert http.get(f"{base}/kpis", params={"period": "5y"}).status_code == 422


def test_unknown_business(client: tuple[TestClient, str]) -> None:
    http, _ = client
    response = http.get(f"/api/v1/businesses/{uuid.uuid4()}/dashboard/kpis")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Business not found."}}
