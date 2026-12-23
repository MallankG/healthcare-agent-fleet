"""Rate limiting: per user, per chat, per address, and repeated bad tokens."""
import pytest
from starlette.requests import Request

from app import config, ratelimit
from app.main import client_address
from conftest import ALICE, BOB, auth


@pytest.fixture
def now(monkeypatch):
    t = [1000.0]
    monkeypatch.setattr(ratelimit, "_now", lambda: t[0])
    return t


def test_bucket_allows_a_burst_then_refills_steadily(now):
    assert [ratelimit.wait_seconds("k", 60) for _ in range(60)] == [0.0] * 60
    assert ratelimit.wait_seconds("k", 60) == pytest.approx(1.0)  # 60/min = one token a second
    now[0] += 1
    assert ratelimit.wait_seconds("k", 60) == 0.0
    assert ratelimit.wait_seconds("k", 60) > 0
    now[0] += 3600  # a long idle never banks more than the bucket size
    assert sum(ratelimit.wait_seconds("k", 60) == 0.0 for _ in range(100)) == 60


def test_keys_are_independent_and_memory_is_bounded(now, monkeypatch):
    assert ratelimit.wait_seconds("a", 1) == 0.0 and ratelimit.wait_seconds("a", 1) > 0
    assert ratelimit.wait_seconds("b", 1) == 0.0
    monkeypatch.setattr(ratelimit, "MAX_KEYS", 10)
    for i in range(50):
        ratelimit.wait_seconds(f"flood-{i}", 1)
    assert len(ratelimit._buckets) <= 11


def test_per_user_limit_returns_429_with_retry_after(client, monkeypatch, now):
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MIN", 3)
    codes = [client.get("/me", headers=ALICE).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    blocked = client.get("/me", headers=ALICE)
    assert blocked.headers["Retry-After"] == "20"  # 3 a minute = one token every 20 seconds
    assert client.get("/me", headers=BOB).status_code == 200  # one user's burst does not affect another
    now[0] += 20
    assert client.get("/me", headers=ALICE).status_code == 200


def test_chat_has_its_own_tighter_limit(client, monkeypatch, now):
    from google.adk.models import BaseLlm, LlmResponse
    from google.genai import types

    from app import chat

    class Echo(BaseLlm):
        model: str = "echo"

        async def generate_content_async(self, llm_request, stream=False):
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="ok")]))

    chat.configure(model=Echo())
    monkeypatch.setattr(config, "CHAT_LIMIT_PER_MIN", 2)
    codes = [client.post("/chat", json={"message": "hi"}, headers=ALICE).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.get("/slots", headers=ALICE).status_code == 200  # the rest of the portal is unaffected


def test_repeated_bad_tokens_from_one_address_are_cut_off(client, monkeypatch, now):
    monkeypatch.setattr(config, "AUTH_FAIL_LIMIT_PER_MIN", 3)
    bad = {"Authorization": "Bearer not-a-token"}
    assert [client.get("/me", headers=bad).status_code for _ in range(5)] == [401, 401, 401, 429, 429]
    # even a valid token from that address waits: the address is the suspect
    assert client.get("/me", headers=ALICE).status_code == 429
    assert client.get("/healthz").status_code == 200  # health checks are never limited
    now[0] += 60
    assert client.get("/me", headers=ALICE).status_code == 200


def test_per_address_ceiling(client, monkeypatch, now):
    monkeypatch.setattr(config, "IP_LIMIT_PER_MIN", 4)
    codes = [client.get("/me", headers=auth(f"pat-{i}", "patient")).status_code for i in range(6)]
    assert codes == [200, 200, 200, 200, 429, 429]


def _request(xff: str | None, peer="10.0.0.9") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_client_address_cannot_be_spoofed_through_the_forwarded_header(monkeypatch):
    spoofed = "1.1.1.1, 203.0.113.7"  # the client wrote 1.1.1.1; Cloud Run appended the real address
    monkeypatch.setattr(config, "TRUSTED_PROXY_HOPS", 0)
    assert client_address(_request(spoofed)) == "10.0.0.9"
    monkeypatch.setattr(config, "TRUSTED_PROXY_HOPS", 1)
    assert client_address(_request(spoofed)) == "203.0.113.7"
    monkeypatch.setattr(config, "TRUSTED_PROXY_HOPS", 2)  # behind the load balancer: client, then LB
    assert client_address(_request("1.1.1.1, 203.0.113.7, 35.191.0.1")) == "203.0.113.7"
    assert client_address(_request(None)) == "10.0.0.9"  # header missing: fall back to the socket


def test_gemini_budget_answers_busy_when_spent(monkeypatch):
    import asyncio

    from app import agent, config

    monkeypatch.setattr(config, "MODEL_CALLS_PER_MIN", 100000)
    monkeypatch.setattr(config, "MODEL_CALLS_PER_DAY", 2)
    assert asyncio.run(agent.gemini_budget(None, None)) is None
    assert asyncio.run(agent.gemini_budget(None, None)) is None
    busy = asyncio.run(agent.gemini_budget(None, None))
    assert busy.content.parts[0].text == agent.BUSY

    ratelimit.reset()
    monkeypatch.setattr(config, "MODEL_CALLS_PER_MIN", 1)  # burst of 2, then the next slot is 60 s away
    assert asyncio.run(agent.gemini_budget(None, None)) is None
    assert asyncio.run(agent.gemini_budget(None, None)) is None
    assert asyncio.run(agent.gemini_budget(None, None)).content.parts[0].text == agent.BUSY


def test_burst_caps_the_bucket():
    assert ratelimit.wait_seconds("b", 60, burst=2) == 0
    assert ratelimit.wait_seconds("b", 60, burst=2) == 0
    assert ratelimit.wait_seconds("b", 60, burst=2) > 0
