"""Sign-in, sessions and passwords."""

import logging
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, UnprocessableError
from app.core.security import (
    DUMMY_HASH,
    hash_password,
    hash_token,
    new_session_token,
    password_problem,
    verify_password,
)
from app.models import User, UserSession

logger = logging.getLogger(__name__)
# Refresh `last_seen_at` at most this often, so reads don't turn every request into a write.
TOUCH_INTERVAL = timedelta(minutes=5)


class AuthenticationError(AppError):
    status_code = 401
    code = "unauthenticated"


class TooManyAttemptsError(AppError):
    status_code = 429
    code = "too_many_attempts"


class _LoginThrottle:
    """Counts failed sign-ins per email in memory.

    Limitation: per process. With several API workers or servers, use a shared store (Redis)."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _window(self) -> float:
        return get_settings().login_lockout_minutes * 60

    def _prune(self, key: str, now: float) -> deque[float]:
        attempts = self._failures[key]
        while attempts and now - attempts[0] > self._window():
            attempts.popleft()
        return attempts

    def check(self, key: str) -> None:
        with self._lock:
            attempts = self._prune(key, time.monotonic())
            if len(attempts) >= get_settings().login_max_failures:
                retry = int(self._window() - (time.monotonic() - attempts[0])) // 60 + 1
                raise TooManyAttemptsError(
                    f"Too many failed sign-in attempts. Try again in about {retry} minute(s)."
                )

    def fail(self, key: str) -> None:
        with self._lock:
            self._failures[key].append(time.monotonic())

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)


login_throttle = _LoginThrottle()


def _now() -> datetime:
    return datetime.now(UTC)


def login(
    session: Session, email: str, password: str, *, user_agent: str | None, ip: str | None
) -> tuple[str, UserSession, User]:
    """Verify credentials and open a session. Returns the raw token (shown once)."""
    key = email.strip().lower()
    login_throttle.check(key)
    user = session.scalars(select(User).where(func.lower(User.email) == key)).first()

    # Always run one password check so unknown emails take as long as wrong passwords.
    valid = verify_password(
        password, user.password_hash if user and user.password_hash else DUMMY_HASH
    )
    if not (user and user.password_hash and user.is_active and valid):
        login_throttle.fail(key)
        logger.info("Failed sign-in for %s", key)
        # One message for every case: don't reveal which emails exist or are disabled.
        raise AuthenticationError("Incorrect email or password.")

    login_throttle.reset(key)
    token = new_session_token()
    now = _now()
    record = UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=now + timedelta(hours=get_settings().session_ttl_hours),
        last_seen_at=now,
        user_agent=(user_agent or "")[:255] or None,
        ip_address=(ip or "")[:45] or None,
    )
    user.last_login_at = now
    session.add(record)
    session.commit()
    logger.info("User %s signed in", user.id)
    return token, record, user


def resolve(session: Session, token: str) -> tuple[User, UserSession]:
    """The user behind a session token, or AuthenticationError."""
    record = session.scalars(
        select(UserSession).where(UserSession.token_hash == hash_token(token))
    ).first()
    now = _now()
    if record is None or record.revoked_at is not None or record.expires_at <= now:
        raise AuthenticationError("Your session has expired. Please sign in again.")
    user = record.user
    if not user.is_active:
        raise AuthenticationError("This account is disabled.")
    if now - record.last_seen_at > TOUCH_INTERVAL:
        record.last_seen_at = now
        session.commit()
    return user, record


def logout(session: Session, record: UserSession) -> None:
    record.revoked_at = _now()
    session.commit()


def change_password(
    session: Session, user: User, current_session: UserSession, current: str, new: str
) -> None:
    if not user.password_hash or not verify_password(current, user.password_hash):
        raise UnprocessableError("Your current password is incorrect.")
    problem = password_problem(new)
    if problem:
        raise UnprocessableError(problem)
    if current == new:
        raise UnprocessableError("Choose a password different from the current one.")
    user.password_hash = hash_password(new)
    # Sign out everywhere else: a password change should lock out anyone who knew the old one.
    session.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.id != current_session.id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=_now())
    )
    session.commit()
    logger.info("User %s changed their password", user.id)
