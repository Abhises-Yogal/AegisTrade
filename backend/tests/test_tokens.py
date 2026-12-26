from datetime import timedelta

import jwt
import pytest

from app.config import settings
from app.security import create_access_token, decode_access_token, utcnow

USER_ID = "11111111-1111-1111-1111-111111111111"


FAMILY_ID = "44444444-4444-4444-4444-444444444444"


def forge(**overrides):
    """Build a token with the right key, then break one property."""
    now = utcnow()
    claims = {
        "sub": USER_ID,
        "role": "user",
        "sid": FAMILY_ID,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    claims.update(overrides)
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def test_roundtrip_carries_expected_claims():
    claims = decode_access_token(create_access_token(USER_ID, "user", FAMILY_ID))
    assert claims["sub"] == USER_ID
    assert claims["role"] == "user"
    assert claims["sid"] == FAMILY_ID
    assert claims["iss"] == settings.jwt_issuer
    assert claims["aud"] == settings.jwt_audience
    assert claims["exp"] - claims["iat"] == settings.access_ttl_min * 60
    assert claims["jti"]


def test_each_token_has_a_unique_jti():
    first = decode_access_token(create_access_token(USER_ID, "user", FAMILY_ID))
    second = decode_access_token(create_access_token(USER_ID, "user", FAMILY_ID))
    assert first["jti"] != second["jti"]


def test_expired_token_is_rejected():
    expired = forge(exp=utcnow() - timedelta(seconds=1))
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired)


def test_wrong_signing_key_is_rejected():
    token = jwt.encode({"sub": USER_ID}, "a-completely-different-secret-key-1234567890", "HS256")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token)


def test_wrong_audience_and_issuer_are_rejected():
    with pytest.raises(jwt.InvalidAudienceError):
        decode_access_token(forge(aud="someone-else"))
    with pytest.raises(jwt.InvalidIssuerError):
        decode_access_token(forge(iss="someone-else"))


def test_missing_required_claim_is_rejected():
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_access_token(_without("sub"))


def _without(claim: str) -> str:
    now = utcnow()
    claims = {
        "sub": USER_ID,
        "sid": FAMILY_ID,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    del claims[claim]
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def test_alg_none_token_is_rejected():
    now = utcnow()
    claims = {
        "sub": USER_ID,
        "sid": FAMILY_ID,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    unsigned = jwt.encode(claims, key=None, algorithm="none")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(unsigned)


def test_other_hmac_algorithm_is_rejected():
    now = utcnow()
    claims = {
        "sub": USER_ID,
        "sid": FAMILY_ID,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm="HS512")
    with pytest.raises(jwt.InvalidAlgorithmError):
        decode_access_token(token)
