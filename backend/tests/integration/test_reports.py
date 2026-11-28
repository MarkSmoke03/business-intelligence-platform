"""CSV reports: content matches the screens, formulas are neutralised, access is scoped."""

import csv
import io
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.models import Expense
from app.models.enums import ExpenseCategory
from app.services.reports import REPORTS, safe_cell
from tests.conftest import make_client, truncate_all
from tests.integration.test_dashboard_metrics import PARAMS, TODAY, build_dataset

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def base(session_factory: sessionmaker[Session], test_engine: Any) -> str:
    truncate_all(test_engine)
    with session_factory() as session:
        business_id = build_dataset(session)
        # Imported text that a spreadsheet would execute as a formula.
        session.add(
            Expense(
                business_id=business_id,
                category=ExpenseCategory.OTHER,
                description='=HYPERLINK("http://evil.example","click")',
                amount=Decimal("5"),
                expense_date=date(2026, 3, 3),
            )
        )
        session.commit()
    return f"/api/v1/businesses/{business_id}/reports"


@pytest.fixture
def http(base: str, session_factory: sessionmaker[Session]) -> tuple[TestClient, str]:
    return make_client(session_factory, today=TODAY), base


def read(client: TestClient, url: str, **params: str) -> tuple[Any, list[list[str]]]:
    response = client.get(url, params=params)
    assert response.status_code == 200, response.text
    text = response.content.decode("utf-8")
    assert text.startswith("﻿")  # BOM so Excel reads UTF-8 correctly
    return response, list(csv.reader(io.StringIO(text.lstrip("﻿"))))


def test_catalogue(http: tuple[TestClient, str]) -> None:
    client, _ = http
    keys = [r["key"] for r in client.get("/api/v1/reports").json()]
    assert keys == list(REPORTS)


def test_management_summary_matches_dashboard(http: tuple[TestClient, str]) -> None:
    client, base = http
    response, rows = read(client, f"{base}/management-summary.csv", **PARAMS)
    assert response.headers["content-type"].startswith("text/csv")
    assert (
        'filename="ledgerlens-management-summary-2026-03-01_to_2026-03-31.csv"'
        in response.headers["content-disposition"]
    )
    table = {r[0]: r for r in rows[1:]}
    assert table["Total Revenue"][1:4] == ["470.00", "390.00", "20.5"]
    assert table["Net Profit"][1:3] == [
        "45.00",
        "40.00",
    ]  # 50 net profit minus the extra K 5 expense


def test_aged_receivables(http: tuple[TestClient, str]) -> None:
    client, base = http
    _, rows = read(client, f"{base}/aged-receivables.csv")
    assert rows[0][:3] == ["Invoice", "Customer", "Issued"]
    by_invoice = {r[0]: r for r in rows[1:]}
    assert set(by_invoice) == {"INV-1", "INV-4", "INV-5"}
    assert by_invoice["INV-5"][6:10] == ["200.00", "120", "90+", "90"]


def test_stock_valuation_total(http: tuple[TestClient, str]) -> None:
    client, base = http
    _, rows = read(client, f"{base}/stock-valuation.csv")
    assert rows[-1][0] == "TOTAL" and rows[-1][7] == "800.00"


def test_formulas_are_neutralised(http: tuple[TestClient, str]) -> None:
    client, base = http
    _, rows = read(client, f"{base}/expense-register.csv", **PARAMS)
    descriptions = [r[2] for r in rows[1:]]
    assert '\'=HYPERLINK("http://evil.example","click")' in descriptions
    assert safe_cell(-5) == -5  # numbers are not touched
    assert safe_cell("-5 bags") == "'-5 bags"


def test_unknown_report_and_auth(
    http: tuple[TestClient, str], session_factory: sessionmaker[Session]
) -> None:
    client, base = http
    assert client.get(f"{base}/nope.csv").status_code == 404
    anonymous = make_client(session_factory, as_owner=False)
    assert anonymous.get(f"{base}/stock-valuation.csv").status_code == 401


@pytest.mark.parametrize("key", list(REPORTS))
def test_every_report_renders(http: tuple[TestClient, str], key: str) -> None:
    client, base = http
    _, rows = read(client, f"{base}/{key}.csv", **PARAMS)
    assert len(rows) >= 1 and all(rows[0])
