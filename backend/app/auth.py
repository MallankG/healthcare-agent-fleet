"""Authentication and role checks. This is the final authorization boundary:
identity comes from the verified token, never from a request body or the model."""
import os
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

ROLES = {"patient", "clinician", "ops"}
_bearer = HTTPBearer()


@dataclass(frozen=True)
class Principal:
    sub: str
    role: str


def get_principal(cred: HTTPAuthorizationCredentials = Depends(_bearer)) -> Principal:
    # ponytail: HS256 shared secret for local dev. Prod: verify OIDC ID tokens
    # (Identity Platform) against the issuer's JWKS and map claims to roles.
    secret = os.environ["AUTH_JWT_SECRET"]  # no default: refuse to run unauthenticated
    try:
        claims = jwt.decode(
            cred.credentials,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "role"]},
        )
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token")
    if claims["role"] not in ROLES:
        raise HTTPException(403, "unknown role")
    return Principal(sub=claims["sub"], role=claims["role"])


def require_role(*roles: str):
    def dep(p: Principal = Depends(get_principal)) -> Principal:
        if p.role not in roles:
            raise HTTPException(403, "forbidden")
        return p

    return dep
