"""Health, business and import endpoints."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.models import Business, DataImport, ImportRowError, User
from app.models.enums import UserRole
from tests.conftest import FIXTURES, make_client, truncate_all

pytestmark = pytest.mark.integration


@pytest.fixture
def setup(
    session_factory: sessionmaker[Session], test_engine: Any, import_storage: Path
) -> Iterator[tuple[TestClient, str, Path]]:
    truncate_all(test_engine)
    with session_factory() as session:
        biz = Business(name="Import Co", slug="import-co", industry="Retail", city="Lusaka")
        session.add(biz)
        session.flush()
        session.add(
            User(
                business_id=biz.id, email="o@import.example", full_name="Owner", role=UserRole.OWNER
            )
        )
        session.commit()
        business_id = biz.id
    yield make_client(session_factory), f"/api/v1/businesses/{business_id}", import_storage


def test_health_reports_database_and_migration(setup: tuple[TestClient, str, Path]) -> None:
    http, _, _ = setup
    response = http.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "ok"
    assert body["database"]["migration_revision"] == "0002"
    assert response.headers["x-request-id"]


def test_business_and_demo_session(setup: tuple[TestClient, str, Path]) -> None:
    http, base, _ = setup
    assert [b["name"] for b in http.get("/api/v1/businesses").json()] == ["Import Co"]
    me = http.get(f"{base}/session").json()
    assert me["auth_mode"] == "demo"
    assert me["user"]["role"] == "owner"


def upload(http: TestClient, base: str, name: str, content: bytes | None = None) -> Any:
    data = content if content is not None else (FIXTURES / name).read_bytes()
    return http.post(f"{base}/imports", files={"file": (name, data, "text/csv")})


def test_upload_preview_validate_flow(
    setup: tuple[TestClient, str, Path], session_factory: sessionmaker[Session]
) -> None:
    http, base, storage = setup
    response = upload(http, base, "expenses_invalid.csv")
    assert response.status_code == 201
    detail = response.json()
    assert detail["status"] == "uploaded"
    assert detail["total_rows"] == 9
    assert len(detail["preview_rows"]) == 9
    assert detail["preview_rows"][0]["Date"] == "31/11/2026"
    assert [c["name"] for c in detail["detected_columns"]][:2] == ["Date", "Category"]
    mapping = detail["suggested_mappings"]["expenses"]
    assert mapping["amount"] == "Amount (ZMW)"
    assert (storage / f"{detail['id']}.csv").exists()

    validated = http.post(
        f"{base}/imports/{detail['id']}/validate",
        json={"target_entity": "expenses", "column_mapping": mapping},
    ).json()
    assert validated["status"] == "validation_failed"
    assert (validated["valid_rows"], validated["invalid_rows"], validated["error_count"]) == (
        1,
        8,
        8,
    )
    assert validated["errors"][0]["row_number"] == 2
    assert validated["processed_at"] is None  # nothing has been written to business tables

    # Re-validating replaces previous errors rather than accumulating them.
    http.post(
        f"{base}/imports/{detail['id']}/validate",
        json={"target_entity": "expenses", "column_mapping": mapping},
    )
    with session_factory() as session:
        count = len(session.scalars(select(ImportRowError)).all())
    assert count == 8

    history = http.get(f"{base}/imports").json()
    assert [h["status"] for h in history] == ["validation_failed"]


def test_valid_file_validates(setup: tuple[TestClient, str, Path]) -> None:
    http, base, _ = setup
    detail = upload(http, base, "expenses_valid.csv").json()
    result = http.post(
        f"{base}/imports/{detail['id']}/validate",
        json={
            "target_entity": "expenses",
            "column_mapping": detail["suggested_mappings"]["expenses"],
        },
    ).json()
    assert result["status"] == "validated"
    assert (result["valid_rows"], result["error_count"]) == (5, 0)


def test_unparseable_file_is_recorded_as_failed(setup: tuple[TestClient, str, Path]) -> None:
    http, base, _ = setup
    detail = upload(http, base, "malformed_ragged.csv").json()
    assert detail["status"] == "failed"
    assert detail["errors"][0]["error_code"] == "too_many_fields"
    conflict = http.post(
        f"{base}/imports/{detail['id']}/validate",
        json={"target_entity": "expenses", "column_mapping": {}},
    )
    assert conflict.status_code == 409


def test_rejects_unsupported_and_oversized_files(setup: tuple[TestClient, str, Path]) -> None:
    http, base, _ = setup
    for name in ("book.xls", "report.pdf"):
        response = http.post(
            f"{base}/imports", files={"file": (name, b"data", "application/octet-stream")}
        )
        assert response.status_code == 415, name
    limit = get_settings().import_max_file_size_bytes
    big = upload(http, base, "big.csv", b"a\n" + b"1\n" * (limit // 2 + 1))
    assert big.status_code == 413
    assert big.json()["error"]["code"] == "file_too_large"


def test_delete_removes_record_and_file(
    setup: tuple[TestClient, str, Path], session_factory: sessionmaker[Session]
) -> None:
    http, base, storage = setup
    detail = upload(http, base, "expenses_valid.csv").json()
    assert http.delete(f"{base}/imports/{detail['id']}").status_code == 204
    assert not (storage / f"{detail['id']}.csv").exists()
    with session_factory() as session:
        assert session.scalars(select(DataImport)).all() == []
    assert http.get(f"{base}/imports/{detail['id']}").status_code == 404


def test_import_targets_describe_fields(setup: tuple[TestClient, str, Path]) -> None:
    http, _, _ = setup
    targets = {t["target"]: t for t in http.get("/api/v1/import-targets").json()}
    assert set(targets) == {"expenses", "customers", "products"}
    amount = next(f for f in targets["expenses"]["fields"] if f["name"] == "amount")
    assert amount["required"] is True
