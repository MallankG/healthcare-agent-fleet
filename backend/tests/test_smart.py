import urllib.parse

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app import config
from app.fhir import FhirScheduling
from app.smart import SmartAuth

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
TOKEN_URL = "https://ehr.example/oauth2/token"


def test_fetches_a_token_with_a_signed_assertion_and_reuses_it(monkeypatch):
    monkeypatch.setattr(config, "SMART_TOKEN_URL", TOKEN_URL)
    monkeypatch.setattr(config, "SMART_CLIENT_ID", "hygieia-client")
    monkeypatch.setattr(config, "SMART_KEY_ID", "key-1")
    monkeypatch.setattr(config, "SMART_PRIVATE_KEY", PEM)
    token_calls, fhir_auth = [], []

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == TOKEN_URL:
            form = dict(urllib.parse.parse_qsl(request.content.decode()))
            claims = jwt.decode(form["client_assertion"], KEY.public_key(), algorithms=["RS384"], audience=TOKEN_URL)
            assert claims["iss"] == claims["sub"] == "hygieia-client" and claims["jti"]
            assert jwt.get_unverified_header(form["client_assertion"])["kid"] == "key-1"
            assert form["grant_type"] == "client_credentials" and form["client_assertion_type"].endswith("jwt-bearer")
            token_calls.append(1)
            return httpx.Response(200, json={"access_token": f"tok-{len(token_calls)}", "expires_in": 300})
        fhir_auth.append(request.headers["Authorization"])
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    auth = SmartAuth(httpx.Client(transport=transport))
    repo = FhirScheduling("https://ehr.example/fhir", auth)
    repo._http = httpx.Client(base_url="https://ehr.example/fhir/", auth=auth, transport=transport)
    assert repo.get_slot("x") is None and repo.get_appointment("y") is None
    assert fhir_auth == ["Bearer tok-1", "Bearer tok-1"] and len(token_calls) == 1
    auth._expires = 0  # expired: the next call fetches a new one
    repo.get_slot("x")
    assert fhir_auth[-1] == "Bearer tok-2"
