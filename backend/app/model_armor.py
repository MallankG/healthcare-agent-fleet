"""Google Cloud Model Armor client (REST). See guard.py for what this layer is for.

UNVERIFIED against the live service: request and response shapes follow the
public "Sanitize prompts and responses" documentation and are exercised here
only with a fake transport.
"""
import logging

import httpx

from . import config

log = logging.getLogger("model_armor")
_METHOD = {"user": ("sanitizeUserPrompt", "userPromptData"), "model": ("sanitizeModelResponse", "modelResponseData")}
_client: httpx.Client | None = None


def _http() -> httpx.Client:
    global _client
    if _client is None:
        import google.auth
        from google.auth.transport.requests import Request

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])

        def add_token(request: httpx.Request) -> httpx.Request:
            if not creds.valid:
                creds.refresh(Request())
            request.headers["Authorization"] = f"Bearer {creds.token}"
            return request

        _client = httpx.Client(auth=add_token, timeout=5)
    return _client


def allowed(direction: str, text: str) -> bool:
    template = config.MODEL_ARMOR_TEMPLATE
    location = template.split("/locations/")[1].split("/")[0]
    method, field = _METHOD[direction]
    url = f"https://modelarmor.{location}.rep.googleapis.com/v1/{template}:{method}"
    try:
        r = _http().post(url, json={field: {"text": text}})
        r.raise_for_status()
        return r.json()["sanitizationResult"]["filterMatchState"] == "NO_MATCH_FOUND"
    except Exception as e:
        # Fail closed: if screening is configured and unavailable, block the turn.
        log.error("model armor unavailable: %s", type(e).__name__)
        return False
