import base64
from datetime import UTC, datetime

import pytest
from cryptography.exceptions import InvalidTag

from app import security


def test_password_hash_and_verify():
    hashed = security.hash_password("correct-horse-battery")
    assert security.verify_password(hashed, "correct-horse-battery")


def test_wrong_password_is_rejected():
    hashed = security.hash_password("correct-horse-battery")
    assert not security.verify_password(hashed, "wrong-password-123")


def test_hash_uses_argon2id_with_policy_parameters():
    hashed = security.hash_password("correct-horse-battery")
    assert hashed.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert not security.needs_rehash(hashed)


def test_hashes_are_salted():
    assert security.hash_password("same-password-1") != security.hash_password("same-password-1")


def test_garbage_hash_verifies_false_instead_of_raising():
    assert security.verify_password("not-a-real-hash", "anything") is False


def test_pii_encrypt_decrypt_roundtrip():
    token = security.encrypt_pii("user@example.com")
    assert "user@example.com" not in token
    assert security.decrypt_pii(token) == "user@example.com"


def test_pii_encryption_uses_a_fresh_nonce():
    assert security.encrypt_pii("same") != security.encrypt_pii("same")


def test_tampered_ciphertext_is_detected():
    raw = bytearray(base64.b64decode(security.encrypt_pii("user@example.com")))
    raw[-1] ^= 0x01  # flip one bit in the authentication tag
    with pytest.raises(InvalidTag):
        security.decrypt_pii(base64.b64encode(bytes(raw)).decode())


def test_email_hash_ignores_case_and_whitespace():
    assert security.email_lookup_hash("  User@Example.COM ") == security.email_lookup_hash(
        "user@example.com"
    )


def test_email_hash_differs_per_email_and_is_hex_sha256_length():
    first = security.email_lookup_hash("a@example.com")
    assert first != security.email_lookup_hash("b@example.com")
    assert len(first) == 64
    int(first, 16)  # raises if not hex


def test_as_utc_makes_naive_datetimes_aware():
    assert security.as_utc(datetime(2026, 1, 1)).tzinfo == UTC
