"""Patient access: booking rules and the cross-patient boundary."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt

from app import clock
from app.db import db
from conftest import ALICE, BOB, KIM, LEE, T0, auth

SLOT = "slot-prac-kim-20270111-10"
SLOT2 = "slot-prac-kim-20270111-14"


def test_rejects_missing_forged_and_expired_tokens(client):
    assert client.get("/slots").status_code in (401, 403)
    forged = jwt.encode({"sub": "x", "role": "ops", "exp": int(time.time()) + 60}, "wrong-secret-wrong-secret-wrong-00", algorithm="HS256")
    assert client.get("/fleet", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    expired = jwt.encode({"sub": "pat-alice", "role": "patient", "exp": int(time.time()) - 5}, "test-secret-test-secret-test-secret", algorithm="HS256")
    assert client.get("/slots", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_roles_are_enforced_per_route(client):
    assert client.get("/slots", headers=KIM).status_code == 403
    assert client.get("/reviews", headers=ALICE).status_code == 403
    assert client.get("/fleet", headers=KIM).status_code == 403
    assert client.post("/internal/tick", headers=LEE).status_code == 403
    assert client.get("/audit", headers=ALICE).status_code == 403


def test_search_book_and_double_booking(client):
    found = client.get("/slots", params={"service": "cardiology", "location": "Main Clinic"}, headers=ALICE).json()
    assert len(found) == 14 and all(s["location"] == "Main Clinic" for s in found)
    assert client.post("/appointments", json={"slot_id": SLOT}, headers=ALICE).status_code == 201
    assert client.post("/appointments", json={"slot_id": SLOT}, headers=BOB).status_code == 409
    assert SLOT not in [s["id"] for s in client.get("/slots", headers=BOB).json()]
    assert client.post("/appointments", json={"slot_id": "nope"}, headers=BOB).status_code == 404


def test_fifty_concurrent_bookings_yield_one_appointment(client):
    def attempt(i):
        return client.post("/appointments", json={"slot_id": SLOT}, headers=auth(f"pat-load-{i}", "patient")).status_code

    with ThreadPoolExecutor(50) as pool:
        codes = list(pool.map(attempt, range(50)))
    assert codes.count(201) == 1 and codes.count(409) == 49


def test_cross_patient_access_is_rejected(client):
    appt = client.post("/appointments", json={"slot_id": SLOT}, headers=ALICE).json()["id"]
    assert client.get("/appointments", headers=BOB).json() == []
    assert client.delete(f"/appointments/{appt}", headers=BOB).status_code == 404
    assert client.post(f"/appointments/{appt}/reschedule", json={"slot_id": SLOT2}, headers=BOB).status_code == 404
    # identical response for "exists but not yours" and "does not exist"
    assert client.delete(f"/appointments/{appt}", headers=BOB).json() == client.delete("/appointments/missing", headers=BOB).json()
    assert client.delete(f"/appointments/{appt}", headers=ALICE).status_code == 200
    assert client.delete(f"/appointments/{appt}", headers=ALICE).status_code == 409


def test_reschedule_moves_the_booking_atomically(client):
    appt = client.post("/appointments", json={"slot_id": SLOT}, headers=ALICE).json()["id"]
    client.post("/appointments", json={"slot_id": SLOT2}, headers=BOB)
    # target taken: nothing changes
    assert client.post(f"/appointments/{appt}/reschedule", json={"slot_id": SLOT2}, headers=ALICE).status_code == 409
    assert [a["status"] for a in client.get("/appointments", headers=ALICE).json()] == ["booked"]
    other = "slot-prac-haddad-20270112-10"
    new = client.post(f"/appointments/{appt}/reschedule", json={"slot_id": other}, headers=ALICE).json()
    assert new["slot_id"] == other
    free = [s["id"] for s in client.get("/slots", headers=BOB).json()]
    assert SLOT in free and other not in free


def test_minimum_notice_is_enforced_by_the_backend(client):
    clock.freeze(T0 + timedelta(days=1, hours=6))  # 14:00Z; the slot is 10:00 New York = 15:00Z
    assert SLOT not in [s["id"] for s in client.get("/slots", headers=ALICE).json()]
    assert client.post("/appointments", json={"slot_id": SLOT}, headers=ALICE).status_code == 422


def test_waitlist_is_told_when_a_slot_frees_but_nothing_is_booked_for_them(client):
    appt = client.post("/appointments", json={"slot_id": SLOT}, headers=ALICE).json()["id"]
    assert client.post("/waitlist", json={"service": "cardiology"}, headers=BOB).status_code == 201
    client.delete(f"/appointments/{appt}", headers=ALICE)
    inbox = client.get("/messages", headers=BOB).json()
    assert len(inbox) == 1 and "has opened" in inbox[0]["body"] and "emergency" in inbox[0]["body"]
    assert client.get("/appointments", headers=BOB).json() == []
    [confirmation] = client.get("/messages", headers=ALICE).json()  # Alice only sees her own booking confirmation
    assert "is booked for" in confirmation["body"]


def test_reads_and_writes_are_audited_without_content(client):
    client.post("/appointments", json={"slot_id": SLOT}, headers=ALICE)
    client.get("/appointments", headers=ALICE)
    log = client.get("/audit", headers=LEE).json()
    actions = {(e["actor"], e["action"]) for e in log}
    assert ("patient:pat-alice", "appointment.book") in actions
    assert ("patient:pat-alice", "appointment.list") in actions
    assert all(set(e) == {"id", "at", "actor", "action", "resource", "ok", "version"} for e in log)


def test_rate_limit(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "RATE_LIMIT_PER_MIN", 3)
    who = auth("pat-burst", "patient")
    assert [client.get("/me", headers=who).status_code for _ in range(5)] == [200, 200, 200, 429, 429]


def test_log_lines_carry_the_request_trace_and_events_continue_it(client, caplog):
    import json
    import logging

    from app import events, trace
    from app.main import _JsonFormatter

    seen = []
    events.on("test.trace")(lambda key: seen.append(trace.current()))
    trace.start("abc123/456;o=1")
    events.publish("test.trace", key="k")
    assert seen == ["abc123"]
    line = json.loads(_JsonFormatter().format(logging.LogRecord("audit", logging.INFO, "", 0, '{"audit": {"a": 1}}', None, None)))
    assert line["logging.googleapis.com/trace"].endswith("abc123") and line["audit"] == {"a": 1}
