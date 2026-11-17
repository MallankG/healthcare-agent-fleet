"""OIDC verification, exercised with a locally generated signing key."""
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import auth, config

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ISS, AUD, SA = "https://idp.example/hygieia", "hygieia-api", "invoker@proj.iam.gserviceaccount.com"


@pytest.fixture(autouse=True)
def oidc(monkeypatch):
    monkeypatch.setattr(config, "AUTH_MODE", "oidc")
    monkeypatch.setattr(config, "OIDC_ISSUER", ISS)
    monkeypatch.setattr(config, "OIDC_AUDIENCE", AUD)
    monkeypatch.setattr(config, "OIDC_JWKS_URL", "https://idp.example/jwks")
    monkeypatch.setattr(config, "INTERNAL_INVOKER_SA", SA)
    monkeypatch.setattr(config, "INTERNAL_AUDIENCE", "https://api.example")
    monkeypatch.setattr(auth, "_signing_key", lambda url, token: KEY.public_key())


def principal(claims: dict, key=KEY, alg="RS256"):
    token = jwt.encode({"exp": int(time.time()) + 60, **claims}, key, algorithm=alg)
    return auth.get_principal(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))


def rejected(claims: dict, **kw) -> bool:
    with pytest.raises(HTTPException) as e:
        principal(claims, **kw)
    return e.value.status_code == 401


def test_valid_user_token():
    p = principal({"iss": ISS, "aud": AUD, "sub": "pat-alice", "role": "patient"})
    assert (p.sub, p.role) == ("pat-alice", "patient")


def test_rejects_wrong_audience_issuer_signature_and_expiry():
    good = {"iss": ISS, "aud": AUD, "sub": "pat-alice", "role": "patient"}
    assert rejected({**good, "aud": "someone-else"})
    assert rejected({**good, "iss": "https://evil.example"})
    assert rejected(good, key=OTHER)
    assert rejected({**good, "exp": int(time.time()) - 10})
    assert rejected({k: v for k, v in good.items() if k != "role"})


def test_user_token_cannot_claim_the_system_role():
    assert rejected({"iss": ISS, "aud": AUD, "sub": "mallory", "role": "system"})


def test_shared_secret_tokens_are_not_accepted_in_oidc_mode():
    assert rejected({"iss": ISS, "aud": AUD, "sub": "x", "role": "ops"}, key="test-secret-test-secret-test-secret", alg="HS256")


def test_system_role_only_for_the_configured_google_service_account():
    g = {"iss": auth.GOOGLE_ISSUER, "aud": "https://api.example", "sub": "1234", "email_verified": True}
    assert principal({**g, "email": SA}).role == "system"
    assert rejected({**g, "email": "other@proj.iam.gserviceaccount.com"})
    assert rejected({**g, "email": SA, "email_verified": False})
    assert rejected({**g, "email": SA, "aud": "https://other.example"})
