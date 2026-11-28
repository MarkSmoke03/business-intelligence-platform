"""Authentication and authorisation, exercised through real sign-in (no overrides)."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.models import Business, User, UserSession
from app.models.enums import UserRole
from tests.conftest import FIXTURES, make_client, truncate_all

pytestmark = pytest.mark.integration
PASSWORD = "correct-horse-battery"


@pytest.fixture
def world(
    session_factory: sessionmaker[Session], test_engine: Any
) -> Iterator[tuple[TestClient, dict[str, str], sessionmaker[Session]]]:
    truncate_all(test_engine)
    ids: dict[str, str] = {}
    with session_factory() as s:
        a = Business(name="Alpha Ltd", slug="alpha", industry="Retail", city="Lusaka")
        b = Business(name="Beta Ltd", slug="beta", industry="Retail", city="Ndola")
        s.add_all([a, b])
        s.flush()
        hashed = hash_password(PASSWORD)
        for email, role, biz, active in [
            ("owner@alpha.example", UserRole.OWNER, a, True),
            ("manager@alpha.example", UserRole.MANAGER, a, True),
            ("viewer@alpha.example", UserRole.VIEWER, a, True),
            ("gone@alpha.example", UserRole.MANAGER, a, False),
            ("owner@beta.example", UserRole.OWNER, b, True),
        ]:
            s.add(
                User(
                    business_id=biz.id,
                    email=email,
                    full_name=email.split("@")[0],
                    role=role,
                    password_hash=hashed,
                    is_active=active,
                )
            )
        s.commit()
        ids["alpha"], ids["beta"] = str(a.id), str(b.id)
    yield make_client(session_factory, as_owner=False), ids, session_factory


def sign_in(http: TestClient, email: str, password: str = PASSWORD) -> Any:
    return http.post("/api/v1/auth/login", json={"email": email, "password": password})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_sign_in_and_me(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, ids, _ = world
    response = sign_in(http, "Owner@Alpha.example")  # email is case-insensitive
    assert response.status_code == 200
    token = response.json()["token"]
    me = http.get("/api/v1/auth/me", headers=bearer(token)).json()
    assert me["user"]["email"] == "owner@alpha.example"
    assert me["business"]["id"] == ids["alpha"]
    # The same token works as the session cookie (browser requests via the Next.js rewrite).
    http.cookies.set("ll_session", token)
    assert http.get("/api/v1/auth/me").status_code == 200


def test_token_is_stored_hashed(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, factory = world
    token = sign_in(http, "owner@alpha.example").json()["token"]
    with factory() as s:
        stored = s.scalars(select(UserSession)).one()
        assert stored.token_hash != token and len(stored.token_hash) == 64


def test_failures_share_one_message(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, _ = world
    wrong_password = sign_in(http, "owner@alpha.example", "nope")
    unknown_email = sign_in(http, "nobody@alpha.example")
    disabled = sign_in(http, "gone@alpha.example")
    for response in (wrong_password, unknown_email, disabled):
        assert response.status_code == 401
        assert response.json()["error"]["message"] == "Incorrect email or password."


def test_lockout_after_repeated_failures(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, _ = world
    for _ in range(5):
        assert sign_in(http, "owner@alpha.example", "wrong").status_code == 401
    locked = sign_in(http, "owner@alpha.example")  # even the right password is refused now
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "too_many_attempts"
    assert sign_in(http, "manager@alpha.example").status_code == 200  # other users unaffected


def test_endpoints_require_a_session(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, ids, _ = world
    for path in (
        f"/api/v1/businesses/{ids['alpha']}/dashboard/kpis",
        f"/api/v1/businesses/{ids['alpha']}/imports",
        "/api/v1/businesses",
        "/api/v1/auth/me",
    ):
        response = http.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "unauthenticated"
    assert http.get("/api/v1/auth/me", headers=bearer("forged-token")).status_code == 401
    assert http.get("/api/v1/health").status_code == 200  # health stays public


def test_users_only_see_their_own_business(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, ids, _ = world
    token = sign_in(http, "owner@alpha.example").json()["token"]
    assert [b["id"] for b in http.get("/api/v1/businesses", headers=bearer(token)).json()] == [
        ids["alpha"]
    ]
    other = http.get(f"/api/v1/businesses/{ids['beta']}/dashboard/kpis", headers=bearer(token))
    assert other.status_code == 404  # indistinguishable from a business that doesn't exist


def test_logout_revokes_the_session(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, _ = world
    token = sign_in(http, "owner@alpha.example").json()["token"]
    assert http.post("/api/v1/auth/logout", headers=bearer(token)).status_code == 204
    assert http.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401


def test_expired_session_rejected(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, factory = world
    token = sign_in(http, "owner@alpha.example").json()["token"]
    with factory() as s:
        s.execute(update(UserSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
        s.commit()
    response = http.get("/api/v1/auth/me", headers=bearer(token))
    assert response.status_code == 401
    assert "expired" in response.json()["error"]["message"]


def test_viewer_is_read_only(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, ids, _ = world
    token = sign_in(http, "viewer@alpha.example").json()["token"]
    base = f"/api/v1/businesses/{ids['alpha']}"
    assert http.get(f"{base}/imports", headers=bearer(token)).status_code == 200
    upload = http.post(
        f"{base}/imports",
        headers=bearer(token),
        files={"file": ("e.csv", (FIXTURES / "expenses_valid.csv").read_bytes())},
    )
    assert upload.status_code == 403
    assert upload.json()["error"]["code"] == "forbidden"


def test_only_owner_edits_business(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, ids, _ = world
    path = f"/api/v1/businesses/{ids['alpha']}"
    manager = sign_in(http, "manager@alpha.example").json()["token"]
    assert http.patch(path, json={"name": "Hacked"}, headers=bearer(manager)).status_code == 403
    owner = sign_in(http, "owner@alpha.example").json()["token"]
    updated = http.patch(
        path, json={"name": "Alpha Holdings", "date_format": "YYYY-MM-DD"}, headers=bearer(owner)
    )
    assert updated.status_code == 200
    assert (updated.json()["name"], updated.json()["date_format"]) == (
        "Alpha Holdings",
        "YYYY-MM-DD",
    )
    assert (
        http.patch(path, json={"date_format": "nonsense"}, headers=bearer(owner)).status_code == 422
    )


def test_change_password(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, _ = world
    current = sign_in(http, "owner@alpha.example").json()["token"]
    other_device = sign_in(http, "owner@alpha.example").json()["token"]
    url = "/api/v1/auth/change-password"

    wrong = http.post(
        url,
        json={"current_password": "x", "new_password": "a-new-password"},
        headers=bearer(current),
    )
    assert wrong.status_code == 422
    short = http.post(
        url, json={"current_password": PASSWORD, "new_password": "short"}, headers=bearer(current)
    )
    assert short.status_code == 422

    ok = http.post(
        url,
        json={"current_password": PASSWORD, "new_password": "a-new-password"},
        headers=bearer(current),
    )
    assert ok.status_code == 204
    assert (
        http.get("/api/v1/auth/me", headers=bearer(current)).status_code == 200
    )  # this session stays
    assert (
        http.get("/api/v1/auth/me", headers=bearer(other_device)).status_code == 401
    )  # others end
    assert sign_in(http, "owner@alpha.example").status_code == 401
    assert sign_in(http, "owner@alpha.example", "a-new-password").status_code == 200


def test_sign_in_records_last_login(world: tuple[TestClient, dict[str, str], Any]) -> None:
    http, _, factory = world
    sign_in(http, "owner@alpha.example")
    with factory() as s:
        user = s.scalars(select(User).where(User.email == "owner@alpha.example")).one()
        assert user.last_login_at is not None
