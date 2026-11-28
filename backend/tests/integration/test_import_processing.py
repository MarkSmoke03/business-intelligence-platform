"""Phase 4: plan (dry run) and process imports into business records."""

import io
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Business, Customer, Expense, Product, User
from app.models.enums import CustomerType, ExpenseCategory, PaymentMethod, UserRole
from tests.conftest import FIXTURES, make_client, truncate_all

pytestmark = pytest.mark.integration
TODAY = date(2026, 11, 27)


@pytest.fixture
def ctx(
    session_factory: sessionmaker[Session], test_engine: Any, import_storage: Path
) -> Iterator[tuple[TestClient, str, sessionmaker[Session]]]:
    truncate_all(test_engine)
    with session_factory() as s:
        biz = Business(name="Proc Co", slug="proc-co", industry="Retail", city="Lusaka")
        s.add(biz)
        s.flush()
        s.add_all(
            [
                User(
                    business_id=biz.id,
                    email="o@proc.example",
                    full_name="Owner",
                    role=UserRole.OWNER,
                ),
                Customer(
                    business_id=biz.id,
                    code="CUS-900",
                    name="Lusaka Fresh Mart",
                    customer_type=CustomerType.RETAIL,
                    city="Lusaka",
                    email="keep@freshmart.example",
                    credit_limit=Decimal("20000"),
                    payment_terms_days=14,
                ),
                Customer(
                    business_id=biz.id,
                    code="CUS-902",
                    name="Unchanged Traders",
                    customer_type=CustomerType.RETAIL,
                    city="Ndola",
                    credit_limit=Decimal("5000"),
                    payment_terms_days=7,
                ),
                Product(
                    business_id=biz.id,
                    sku="KVD-MM-25B",
                    name="Breakfast Mealie Meal 25kg",
                    category="Staples",
                    unit_of_measure="bag",
                    unit_cost=Decimal("232"),
                    unit_price=Decimal("289"),
                ),
                # Matches row 2 of expenses_valid.csv exactly -> a duplicate.
                Expense(
                    business_id=biz.id,
                    category=ExpenseCategory.TRANSPORT,
                    description="Diesel top-up — Kitwe route",
                    amount=Decimal("4850.00"),
                    expense_date=date(2026, 11, 3),
                    payment_method=PaymentMethod.CASH,
                ),
            ]
        )
        s.commit()
        business_id = biz.id
    yield (
        make_client(session_factory, today=TODAY),
        f"/api/v1/businesses/{business_id}",
        session_factory,
    )


def upload_and_validate(
    http: TestClient, base: str, name: str, target: str, content: bytes | None = None
) -> dict[str, Any]:
    data = content if content is not None else (FIXTURES / name).read_bytes()
    detail = http.post(f"{base}/imports", files={"file": (name, data)}).json()
    mapping = detail["suggested_mappings"][target]
    return http.post(
        f"{base}/imports/{detail['id']}/validate",
        json={"target_entity": target, "column_mapping": mapping},
    ).json()


def test_plan_is_a_dry_run(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, factory = ctx
    detail = upload_and_validate(http, base, "expenses_valid.csv", "expenses")
    plan = http.post(f"{base}/imports/{detail['id']}/plan", json={}).json()
    assert plan["duplicate_policy"] == "skip"
    assert plan["counts"] == {"create": 4, "update": 0, "unchanged": 0, "skip_duplicate": 1}
    duplicate = next(r for r in plan["rows"] if r["action"] == "skip_duplicate")
    assert duplicate["row_number"] == 2
    with factory() as s:
        assert len(s.scalars(select(Expense)).all()) == 1  # nothing written


def test_process_expenses_end_to_end(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, factory = ctx
    before = http.get(
        f"{base}/dashboard/expenses", params={"start_date": "2026-11-01", "end_date": "2026-11-27"}
    ).json()
    detail = upload_and_validate(http, base, "expenses_valid.csv", "expenses")

    response = http.post(
        f"{base}/imports/{detail['id']}/process", json={"duplicate_policy": "skip"}
    )
    assert response.status_code == 200
    done = response.json()
    assert done["status"] == "completed"
    assert done["processed_at"] is not None
    assert done["result_counts"] == {"create": 4, "update": 0, "unchanged": 0, "skip_duplicate": 1}
    assert len(done["processing_summary"]["outcomes"]) == 5

    with factory() as s:
        imported = s.scalars(select(Expense).where(Expense.data_import_id == done["id"])).all()
        assert len(imported) == 4
        flyers = next(e for e in imported if e.description.startswith("Flyers"))
        assert (flyers.amount, flyers.payment_method, flyers.category) == (
            Decimal("950.50"),
            PaymentMethod.BANK_TRANSFER,
            ExpenseCategory.MARKETING,
        )

    # The pipeline is complete: the dashboard now includes the imported expenses.
    after = http.get(
        f"{base}/dashboard/expenses", params={"start_date": "2026-11-01", "end_date": "2026-11-27"}
    ).json()
    added = Decimal("1200") + Decimal("950.50") + Decimal("320.00") + Decimal("6400")
    assert Decimal(after["total"]) - Decimal(before["total"]) == added

    # An import can only be processed once, and is kept as the audit trail.
    assert http.post(f"{base}/imports/{detail['id']}/process", json={}).status_code == 409
    assert http.delete(f"{base}/imports/{detail['id']}").status_code == 409


def test_reimporting_the_same_file_is_detected(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, _ = ctx
    first = upload_and_validate(http, base, "expenses_valid.csv", "expenses")
    http.post(f"{base}/imports/{first['id']}/process", json={})

    second = upload_and_validate(http, base, "expenses_valid.csv", "expenses")
    assert second["duplicate_of"]["id"] == first["id"]
    assert second["duplicate_of"]["status"] == "completed"
    plan = http.post(
        f"{base}/imports/{second['id']}/plan", json={"duplicate_policy": "skip"}
    ).json()
    assert plan["counts"]["create"] == 0 and plan["counts"]["skip_duplicate"] == 5

    anyway = http.post(
        f"{base}/imports/{second['id']}/plan", json={"duplicate_policy": "import_anyway"}
    ).json()
    assert anyway["counts"]["create"] == 5
    assert all(r["matches_existing"] for r in anyway["rows"])

    bad = http.post(f"{base}/imports/{second['id']}/plan", json={"duplicate_policy": "update"})
    assert bad.status_code == 422  # updating is not offered for expenses


def test_invalid_rows_require_explicit_confirmation(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, factory = ctx
    detail = upload_and_validate(http, base, "expenses_invalid.csv", "expenses")
    assert detail["status"] == "validation_failed"

    refused = http.post(f"{base}/imports/{detail['id']}/process", json={})
    assert refused.status_code == 422
    assert "8 row(s) failed validation" in refused.json()["error"]["message"]

    done = http.post(
        f"{base}/imports/{detail['id']}/process", json={"skip_invalid_rows": True}
    ).json()
    assert done["status"] == "completed"
    assert done["processing_summary"]["skipped_invalid_rows"] == 8
    assert done["result_counts"]["create"] == 1
    with factory() as s:
        assert (
            s.scalars(select(Expense).where(Expense.data_import_id == done["id"])).one().description
            == "This row is valid"
        )


def test_customer_updates_respect_keys_and_blank_cells(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, factory = ctx
    detail = upload_and_validate(http, base, "customers_update.csv", "customers")
    assert detail["status"] == "validated"

    skip_plan = http.post(f"{base}/imports/{detail['id']}/plan", json={}).json()
    assert skip_plan["counts"] == {"create": 1, "update": 0, "unchanged": 0, "skip_duplicate": 2}

    plan = http.post(
        f"{base}/imports/{detail['id']}/plan", json={"duplicate_policy": "update"}
    ).json()
    assert plan["counts"] == {"create": 1, "update": 1, "unchanged": 1, "skip_duplicate": 0}
    update = next(r for r in plan["rows"] if r["action"] == "update")
    assert update["changes"] == ["Name", "Credit limit (ZMW)"]

    done = http.post(
        f"{base}/imports/{detail['id']}/process", json={"duplicate_policy": "update"}
    ).json()
    assert done["status"] == "completed"
    with factory() as s:
        fresh = s.scalars(select(Customer).where(Customer.code == "CUS-900")).one()
        assert fresh.name == "Lusaka Fresh Mart Ltd"  # updated
        assert fresh.email == "keep@freshmart.example"  # blank cell did not erase it
        assert fresh.credit_limit == Decimal("30000")
        assert fresh.data_import_id is None  # created before the import; only updated by it
        created = s.scalars(select(Customer).where(Customer.code == "CUS-901")).one()
        assert created.data_import_id is not None
        assert created.customer_type == CustomerType.WHOLESALE
        assert (
            s.scalars(select(Customer).where(Customer.code.ilike("cus-900"))).one().code
            == "CUS-900"
        )


def test_products_create_and_skip(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, factory = ctx
    detail = upload_and_validate(http, base, "products_valid.csv", "products")
    done = http.post(f"{base}/imports/{detail['id']}/process", json={}).json()
    assert done["result_counts"] == {"create": 1, "update": 0, "unchanged": 0, "skip_duplicate": 1}
    with factory() as s:
        assert s.scalars(
            select(Product).where(Product.sku == "KVD-NEW-01")
        ).one().unit_price == Decimal("95.00")
        # Skipped: the existing product keeps its price.
        assert s.scalars(
            select(Product).where(Product.sku == "KVD-MM-25B")
        ).one().unit_price == Decimal("289.00")


def test_excel_upload_processes(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, factory = ctx
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Date", "Category", "Description", "Amount"])
    ws.append([datetime(2026, 11, 20), "Utilities", "Generator diesel", 2500.75])
    buffer = io.BytesIO()
    wb.save(buffer)

    detail = upload_and_validate(http, base, "november.xlsx", "expenses", buffer.getvalue())
    assert detail["file_format"] == "xlsx"
    assert detail["sheet_name"] == "Sheet"
    assert detail["status"] == "validated"
    done = http.post(f"{base}/imports/{detail['id']}/process", json={}).json()
    assert done["status"] == "completed"
    with factory() as s:
        expense = s.scalars(select(Expense).where(Expense.data_import_id == done["id"])).one()
        assert expense.amount == Decimal("2500.75")
        assert expense.payment_method is None  # not in the file: left unknown, not invented


def test_cannot_process_before_validation(ctx: tuple[TestClient, str, Any]) -> None:
    http, base, _ = ctx
    detail = http.post(
        f"{base}/imports", files={"file": ("e.csv", (FIXTURES / "expenses_valid.csv").read_bytes())}
    ).json()
    assert http.post(f"{base}/imports/{detail['id']}/plan", json={}).status_code == 409
    assert http.post(f"{base}/imports/{detail['id']}/process", json={}).status_code == 409
