"""Authentication and role checks: the final authorization boundary.
Identity comes from the verified token, never from a body or the model."""
import threading
import time
from dataclasses import dataclass
from functools import cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config

HUMAN_ROLES = {"patient", "clinician", "ops"}
GOOGLE_ISSUER = "https://accounts.google.com"
GOOGLE_JWKS = "https://www.googleapis.com/oauth2/v3/certs"
_bearer = HTTPBearer()


@dataclass(frozen=True)
class Principal:
    sub: str
    role: str

    @property
    def actor(self) -> str:
        return f"{self.role}:{self.sub}"


@cache
def _jwks(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, cache_keys=True)


def _signing_key(jwks_url: str, token: str):
    return _jwks(jwks_url).get_signing_key_from_jwt(token).key


def _verify_oidc(token: str) -> Principal:
    issuer = jwt.decode(token, options={"verify_signature": False}).get("iss")
    if issuer == config.OIDC_ISSUER:
        jwks, audience = config.OIDC_JWKS_URL, config.OIDC_AUDIENCE
    elif issuer == GOOGLE_ISSUER and config.INTERNAL_INVOKER_SA:
        jwks, audience = GOOGLE_JWKS, config.INTERNAL_AUDIENCE
    else:
        raise jwt.InvalidIssuerError(issuer)
    claims = jwt.decode(
        token,
        _signing_key(jwks, token),
        algorithms=["RS256"],
        audience=audience,
        issuer=issuer,
        options={"require": ["sub", "exp", "aud", "iss"]},
    )
    if issuer == GOOGLE_ISSUER:
        if claims.get("email") != config.INTERNAL_INVOKER_SA or not claims.get("email_verified"):
            raise jwt.InvalidTokenError("not the invoker service account")
        return Principal(sub=claims["email"], role="system")
    role = claims.get(config.OIDC_ROLE_CLAIM)
    if role not in HUMAN_ROLES:  # a human token can never claim `system`
        raise jwt.InvalidTokenError("missing or unknown role")
    return Principal(sub=claims["sub"], role=role)


def _verify_dev(token: str) -> Principal:
    claims = jwt.decode(
        token, config.AUTH_JWT_SECRET, algorithms=["HS256"], options={"require": ["sub", "exp", "role"]}
    )
    if claims["role"] not in HUMAN_ROLES | {"system"}:
        raise jwt.InvalidTokenError("unknown role")
    return Principal(sub=claims["sub"], role=claims["role"])


# ponytail: fixed-window counter in process memory, so the limit is per
# instance. Move to Cloud Armor or a shared store when running >1 instance.
_window: tuple[int, dict[str, int]] = (0, {})
_window_lock = threading.Lock()


def _rate_limit(sub: str) -> None:
    global _window
    minute = int(time.time() // 60)
    with _window_lock:
        if _window[0] != minute:
            _window = (minute, {})
        count = _window[1][sub] = _window[1].get(sub, 0) + 1
    if count > config.RATE_LIMIT_PER_MIN:
        raise HTTPException(429, "rate limit exceeded")


def get_principal(cred: HTTPAuthorizationCredentials = Depends(_bearer)) -> Principal:
    try:
        p = _verify_dev(cred.credentials) if config.AUTH_MODE == "dev" else _verify_oidc(cred.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    _rate_limit(p.sub)
    return p


def require_role(*roles: str):
    def dep(p: Principal = Depends(get_principal)) -> Principal:
        if p.role not in roles:
            raise HTTPException(403, "forbidden")
        return p

    return dep
