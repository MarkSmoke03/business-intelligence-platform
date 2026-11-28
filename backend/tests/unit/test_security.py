from app.core.security import (
    hash_password,
    hash_token,
    new_session_token,
    password_problem,
    verify_password,
)


def test_hash_and_verify() -> None:
    stored = hash_password("ledgerlens-demo")
    assert stored.startswith("scrypt$")
    assert "ledgerlens-demo" not in stored
    assert verify_password("ledgerlens-demo", stored)
    assert not verify_password("ledgerlens-dem0", stored)


def test_each_hash_is_salted() -> None:
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_or_tampered_hashes_fail_closed() -> None:
    stored = hash_password("secret-password")
    *head, key = stored.split("$")
    tampered = "$".join([*head, key[:-4] + "AAAA"])
    for bad in ("", "plain-text", "bcrypt$1$2$3$4$5", tampered, "scrypt$x$8$1$abc$def"):
        assert not verify_password("secret-password", bad)


def test_tokens() -> None:
    a, b = new_session_token(), new_session_token()
    assert a != b and len(a) >= 40
    assert hash_token(a) == hash_token(a) and len(hash_token(a)) == 64


def test_password_policy() -> None:
    assert password_problem("short") is not None
    assert password_problem("long-enough-passphrase") is None
    assert password_problem("x" * 300) is not None
