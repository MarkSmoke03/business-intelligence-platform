"""Shared test fixtures.

Integration tests run against a real PostgreSQL database (TEST_DATABASE_URL). The schema is
rebuilt with Alembic at the start of the session, which also verifies the migrations work.
If the database is unreachable, integration tests are skipped with an explicit reason.
"""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import business_today, get_current_user
from app.core.config import BACKEND_ROOT, get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import User
from app.models.enums import UserRole
from app.services.auth import login_throttle

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    url = get_settings().test_database_url
    engine = create_engine(url, future=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as exc:
        pytest.skip(f"Test database unavailable ({url.split('@')[-1]}): {exc.orig}")

    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def session_factory(test_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def truncate_all(engine: Engine) -> None:
    names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {names} CASCADE"))


@pytest.fixture
def import_storage(tmp_path: Path) -> Iterator[Path]:
    settings = get_settings()
    original = settings.import_storage_dir
    settings.import_storage_dir = tmp_path / "imports"
    yield settings.import_storage_dir
    settings.import_storage_dir = original


def _first_owner(session: Session = Depends(get_db)) -> User:
    user = session.scalars(
        select(User).where(User.role == UserRole.OWNER).order_by(User.created_at)
    ).first()
    if user is None:
        raise RuntimeError("The test dataset has no owner user")
    return user


def make_client(
    factory: sessionmaker[Session], today: date | None = None, *, as_owner: bool = True
) -> TestClient:
    """A client bound to the test database.

    as_owner=True signs every request in as the dataset's owner (most tests are about data, not
    authentication). Use as_owner=False to exercise real sign-in (tests/integration/test_auth.py).
    """

    def override_get_db() -> Iterator[Session]:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    if today is not None:
        app.dependency_overrides[business_today] = lambda: today
    if as_owner:
        app.dependency_overrides[get_current_user] = _first_owner
    else:
        # Overrides live on the shared app: undo one left by an earlier client in this test.
        app.dependency_overrides.pop(get_current_user, None)
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clear_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()
    login_throttle.reset()
