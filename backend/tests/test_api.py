import os
import time

os.environ["AUTH_JWT_SECRET"] = "test-secret-test-secret-test-secret"

import jwt
import pytest
from fastapi.testclient import TestClient

from app import store
from app.main import app

client = TestClient(app)


def auth(sub: str, role: str) -> dict:
    token = jwt.encode(
        {"sub": sub, "role": role, "exp": int(time.time()) + 60},
        os.environ["AUTH_JWT_SECRET"],
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


ALICE, BOB = auth("pat-alice", "patient"), auth("pat-bob", "patient")
DOC, OPS = auth("dr-kim", "clinician"), auth("ops-lee", "ops")


@pytest.fixture(autouse=True)
def fresh_store():
    store.reset()


def test_rejects_missing_and_forged_tokens():
    assert client.get("/slots").status_code in (401, 403)
    forged = jwt.encode({"sub": "x", "role": "ops", "exp": int(time.time()) + 60}, "wrong-secret-wrong-secret-wrong-00", algorithm="HS256")
    assert client.get("/slots", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_booking_and_double_booking():
    appt = client.post("/appointments", json={"slot_id": "slot-1"}, headers=ALICE)
    assert appt.status_code == 201
    assert client.post("/appointments", json={"slot_id": "slot-1"}, headers=BOB).status_code == 409
    assert "slot-1" not in [s["id"] for s in client.get("/slots", headers=BOB).json()]


def test_cross_patient_access_is_rejected():
    appt_id = client.post("/appointments", json={"slot_id": "slot-1"}, headers=ALICE).json()["id"]
    assert client.get("/appointments", headers=BOB).json() == []
    assert client.delete(f"/appointments/{appt_id}", headers=BOB).status_code == 404
    assert client.delete(f"/appointments/{appt_id}", headers=ALICE).status_code == 200
    assert "slot-1" in [s["id"] for s in client.get("/slots", headers=BOB).json()]


def test_recovery_escalation_goes_to_a_clinician():
    assert client.post("/recovery/checkins", json={"pain": 3, "fever": False}, headers=ALICE).json()["escalated"] is False
    r = client.post("/recovery/checkins", json={"pain": 9, "fever": False}, headers=ALICE).json()
    assert r["escalated"] is True
    assert client.get("/reviews", headers=ALICE).status_code == 403
    assert client.get("/reviews", headers=OPS).json() == []  # ops cannot see clinical reviews
    assert [x["id"] for x in client.get("/reviews", headers=DOC).json()] == [r["review_id"]]
    assert client.post(f"/reviews/{r['review_id']}/decision", json={"approve": True}, headers=OPS).status_code == 404
    assert client.post(f"/reviews/{r['review_id']}/decision", json={"approve": True}, headers=DOC).json()["decided_by"] == "dr-kim"


def test_purchase_order_stops_at_human_approval():
    assert client.post("/supply/replenishment", json={"item": "saline-1l"}, headers=OPS).json()["po"] is None
    r = client.post("/supply/replenishment", json={"item": "gloves-m"}, headers=OPS).json()
    po_id = r["po"]["id"]
    assert store.purchase_orders[po_id]["status"] == "draft"
    assert client.post(f"/reviews/{r['review_id']}/decision", json={"approve": True}, headers=DOC).status_code == 404
    assert store.purchase_orders[po_id]["status"] == "draft"
    assert client.post(f"/reviews/{r['review_id']}/decision", json={"approve": True}, headers=OPS).status_code == 200
    assert store.purchase_orders[po_id]["status"] == "authorized"
    # a decision is final
    assert client.post(f"/reviews/{r['review_id']}/decision", json={"approve": False}, headers=OPS).status_code == 404
