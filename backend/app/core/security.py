"""Password hashing and session tokens.

Passwords use scrypt (Python standard library): a deliberately slow, memory-hard function,
so stolen hashes are expensive to brute-force. Each hash carries its own random salt and
cost parameters, so the parameters can be raised later without breaking existing users.

Session tokens are 256-bit random values. Only their SHA-256 hash is stored server-side.
"""

import base64
import hashlib
import hmac
import secrets

_SCRYPT_N = 2**14  # CPU/memory cost
_SCRYPT_R = 8
_SCRYPT_P = 1
_KEY_LENGTH = 32
MIN_PASSWORD_LENGTH = 10


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def hash_password(password: str) -> str:
    """Return a self-describing hash: scrypt$N$r$p$salt$key."""
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_KEY_LENGTH,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(key)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, key_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(key_b64)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=base64.b64decode(salt_b64),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)  # constant-time comparison


# Verified against when the email is unknown, so failed logins take the same time whether or
# not the account exists (prevents discovering valid emails by timing).
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def password_problem(password: str) -> str | None:
    """A minimal, explainable policy: length over complexity rules."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Use at least {MIN_PASSWORD_LENGTH} characters."
    if len(password) > 256:
        return "Use at most 256 characters."
    return None
