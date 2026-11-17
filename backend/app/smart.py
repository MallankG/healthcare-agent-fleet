"""SMART Backend Services authentication, for connecting to a hospital's own
FHIR server (FHIR_AUTH=smart). The client proves its identity with a signed
JWT and receives a short-lived access token.

UNVERIFIED against a real EHR: exercised only with a fake token endpoint.
"""
import threading
import time
import uuid

import httpx
import jwt

from . import config


class SmartAuth:
    def __init__(self, http: httpx.Client | None = None) -> None:
        self._http = http or httpx.Client(timeout=10)
        self._token = ""
        self._expires = 0.0
        self._lock = threading.Lock()

    def _fetch(self) -> None:
        now = int(time.time())
        assertion = jwt.encode(
            {
                "iss": config.SMART_CLIENT_ID,
                "sub": config.SMART_CLIENT_ID,
                "aud": config.SMART_TOKEN_URL,
                "jti": uuid.uuid4().hex,
                "exp": now + 300,  # the spec allows at most five minutes
            },
            config.SMART_PRIVATE_KEY,
            algorithm="RS384",
            headers={"kid": config.SMART_KEY_ID},
        )
        r = self._http.post(
            config.SMART_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "scope": config.SMART_SCOPE,
                "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                "client_assertion": assertion,
            },
        )
        r.raise_for_status()
        body = r.json()
        self._token = body["access_token"]
        self._expires = time.time() + int(body.get("expires_in", 300)) - 30  # refresh a little early

    def __call__(self, request: httpx.Request) -> httpx.Request:
        with self._lock:
            if time.time() >= self._expires:
                self._fetch()
        request.headers["Authorization"] = f"Bearer {self._token}"
        return request
