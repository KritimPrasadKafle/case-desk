"""Password hashing and access tokens. No database involved."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_a_password_verifies_against_its_own_hash_only():
    hashed = hash_password("correct-horse-battery")
    assert verify_password("correct-horse-battery", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_the_hash_is_salted_and_never_contains_the_password():
    first, second = hash_password("same-password"), hash_password("same-password")
    assert first != second
    assert "same-password" not in first


def test_verifying_against_something_that_is_not_a_hash_returns_false():
    assert verify_password("anything", "not-a-hash") is False


def test_a_token_carries_the_user_the_organisation_and_the_role():
    user_id, organisation_id = uuid.uuid4(), uuid.uuid4()
    token = create_access_token(user_id=user_id, organisation_id=organisation_id, role="reviewer")
    payload = decode_access_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["org"] == str(organisation_id)
    assert payload["role"] == "reviewer"
    assert payload["exp"] > payload["iat"]


def test_a_changed_token_is_rejected():
    token = create_access_token(user_id=uuid.uuid4(), organisation_id=uuid.uuid4(), role="admin")
    header, payload, signature = token.split(".")
    forged = ".".join([header, payload, signature[::-1]])
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(forged)


def test_a_token_signed_with_another_key_is_rejected():
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "some-other-key-that-is-long-enough-for-hs256",
        algorithm=ALGORITHM,
    )
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token)


def test_an_expired_token_is_rejected():
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        get_settings().jwt_secret,
        algorithm=ALGORITHM,
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)
