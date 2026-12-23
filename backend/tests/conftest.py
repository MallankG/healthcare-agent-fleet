import os

os.environ.update(
    AUTH_MODE="dev",
    AUTH_JWT_SECRET="test-secret-test-secret-test-secret",
    DB_BACKEND="memory",
    EVENT_BUS="inline",
    FHIR_BASE_URL="",
    RATE_LIMIT_PER_MIN="100000",
    WORKERS_ENABLED="true",
    CHAT_LIMIT_PER_MIN="100000",
    IP_LIMIT_PER_MIN="100000",
    AUTH_FAIL_LIMIT_PER_MIN="100000",
    MODEL_CALLS_PER_MIN="100000",
    MODEL_CALLS_PER_DAY="100000",
)

import time
from datetime import datetime, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app import clock, ratelimit, seed, supplier
from app.main import app

T0 = datetime(2027, 1, 10, 8, 0, tzinfo=timezone.utc)


def auth(sub: str, role: str) -> dict:
    token = jwt.encode({"sub": sub, "role": role, "exp": int(time.time()) + 600}, os.environ["AUTH_JWT_SECRET"], algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


ALICE, BOB = auth("pat-alice", "patient"), auth("pat-bob", "patient")
KIM, RUIZ = auth("prac-kim", "clinician"), auth("prac-ruiz", "clinician")
LEE, MORA = auth("ops-lee", "ops"), auth("ops-mora", "ops")
SYSTEM = auth("scheduler", "system")


@pytest.fixture(autouse=True)
def fresh():
    clock.freeze(T0)
    seed.memory()
    supplier.orders.clear()
    ratelimit.reset()
    supplier.quote_note = "Standard terms apply."
    yield
    clock.freeze(None)


@pytest.fixture
def client():
    return TestClient(app)
