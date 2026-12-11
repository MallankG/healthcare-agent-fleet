"""Referral rule, pre-visit reminders, recovery timeline/adherence, stored chat sessions."""
import asyncio
from datetime import timedelta

from google.adk.models import BaseLlm, LlmResponse
from google.genai import types

from app import chat, clock, outreach
from app.db import db
from app.sessions import StoredSessionService
from conftest import ALICE, BOB, KIM, RUIZ, SYSTEM, T0

ORTHO = "slot-prac-osei-20270111-10"  # referral-only service
CARDIO = "slot-prac-kim-20270111-10"


# --- referrals -----------------------------------------------------------------
def test_referral_only_service_needs_a_referral_from_the_care_team(client):
    assert {s["id"]: s["requires_referral"] for s in client.get("/services", headers=ALICE).json()}["orthopedics"] is True
    r = client.post("/appointments", json={"slot_id": ORTHO}, headers=ALICE)
    assert r.status_code == 422 and "referral" in r.json()["detail"]
    assert client.post("/clinician/referrals", json={"patient_id": "pat-alice", "service": "orthopedics"}, headers=RUIZ).status_code == 404
    assert client.post("/clinician/referrals", json={"patient_id": "pat-alice", "service": "nope"}, headers=KIM).status_code == 404
    assert client.post("/clinician/referrals", json={"patient_id": "pat-alice", "service": "orthopedics"}, headers=ALICE).status_code == 403
    assert client.post("/clinician/referrals", json={"patient_id": "pat-alice", "service": "orthopedics"}, headers=KIM).status_code == 201
    assert [x["service"] for x in client.get("/referrals", headers=ALICE).json()] == ["orthopedics"]
    assert client.get("/referrals", headers=BOB).json() == []
    assert any("referred you to orthopedics" in m["body"] for m in client.get("/messages", headers=ALICE).json())
    assert client.post("/appointments", json={"slot_id": ORTHO}, headers=ALICE).status_code == 201
    assert client.post("/appointments", json={"slot_id": "slot-prac-osei-20270111-14"}, headers=BOB).status_code == 422


def test_reschedule_into_a_referral_only_service_is_checked_too(client):
    appt = client.post("/appointments", json={"slot_id": CARDIO}, headers=BOB).json()["id"]
    assert client.post(f"/appointments/{appt}/reschedule", json={"slot_id": ORTHO}, headers=BOB).status_code == 422
    assert client.post("/appointments", json={"slot_id": CARDIO}, headers=ALICE).status_code == 409  # Bob still holds it


# --- pre-visit reminders -----------------------------------------------------------
def tick(client, at):
    clock.freeze(at)
    return client.post("/internal/tick", headers=SYSTEM).json()


def test_reminder_once_in_the_24_hours_before_a_visit(client):
    client.post("/appointments", json={"slot_id": CARDIO}, headers=ALICE)  # Jan 11 10:00 New York = 15:00Z
    far = client.post("/appointments", json={"slot_id": "slot-prac-kim-20270114-10"}, headers=BOB).json()["id"]
    gone = client.post("/appointments", json={"slot_id": "slot-prac-kim-20270111-14"}, headers=BOB).json()["id"]
    client.delete(f"/appointments/{gone}", headers=BOB)
    assert tick(client, T0)["visit_reminders"] == 0  # 31 h away
    assert tick(client, T0 + timedelta(hours=8))["visit_reminders"] == 1  # 23 h away
    assert tick(client, T0 + timedelta(hours=9))["visit_reminders"] == 0  # never twice
    reminders = [m for m in outreach.inbox("pat-alice") if m["body"].startswith("Reminder: your cardiology")]
    assert len(reminders) == 1 and "Monday 11 January at 10:00 AM" in reminders[0]["body"]
    assert not any(m["id"] in (f"visit-reminder-{far}", f"visit-reminder-{gone}") for m in outreach.inbox("pat-bob"))


def test_no_reminders_while_workers_are_off(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "WORKERS_ENABLED", False)
    client.post("/appointments", json={"slot_id": CARDIO}, headers=ALICE)
    assert tick(client, T0 + timedelta(hours=8)) == {"workers_enabled": False}


# --- recovery timeline and adherence -------------------------------------------------
def test_timeline_and_adherence(client):
    client.post("/clinician/episodes", json={"patient_id": "pat-alice", "plan_id": "knee-replacement"}, headers=KIM)
    clock.freeze(T0 + timedelta(hours=1))
    client.post("/recovery/checkins", json={"pain": 3, "fever": False}, headers=ALICE)  # day 1 answered
    clock.freeze(T0 + timedelta(days=2, hours=6))  # day 2 window closed unanswered, day 3 open
    [ep] = client.get("/recovery", headers=ALICE).json()["episodes"]
    assert [d["status"] for d in ep["timeline"]] == ["answered", "missed", "due"] + ["upcoming"] * 4
    a = ep["adherence"]
    assert (a["answered"], a["missed"], a["total"], a["rate"], a["escalations"]) == (1, 1, 7, 0.5, 0)
    assert a["next"]["day"] == 3
    client.post("/recovery/checkins", json={"pain": 9, "fever": True}, headers=ALICE)
    [p] = [x for x in client.get("/clinician/patients", headers=KIM).json() if x["patient_id"] == "pat-alice"]
    assert p["episodes"][0]["adherence"]["answered"] == 2 and p["episodes"][0]["adherence"]["escalations"] == 1
    assert client.get("/clinician/patients/pat-alice/recovery", headers=KIM).json()["episodes"][0]["timeline"][2]["status"] == "answered"


def test_adherence_rate_is_unknown_before_any_window_closes(client):
    client.post("/clinician/episodes", json={"patient_id": "pat-alice", "plan_id": "knee-replacement"}, headers=KIM)
    [ep] = client.get("/recovery", headers=ALICE).json()["episodes"]
    assert ep["adherence"]["rate"] is None and ep["timeline"][0]["status"] == "due"


# --- stored chat sessions -------------------------------------------------------------
class Echo(BaseLlm):
    model: str = "echo"

    async def generate_content_async(self, llm_request, stream=False):
        n = sum(1 for c in llm_request.contents if c.role == "user")
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=f"turn {n}")]))


def test_a_conversation_survives_a_restart_and_stays_with_its_patient(client):
    chat.configure(model=Echo())
    sid = client.post("/chat", json={"message": "hi"}, headers=ALICE).json()["session_id"]
    chat.configure(model=Echo())  # a new runner = a restarted or different server instance
    r = client.post("/chat", json={"message": "again", "session_id": sid}, headers=ALICE).json()
    assert r["reply"] == "turn 2"  # the model saw the earlier turn: history came back from the store
    assert client.post("/chat", json={"message": "x", "session_id": sid}, headers=BOB).status_code == 404
    assert db.get("chat_sessions", f"relay:pat-alice:{sid}")["session"]["state"]["patient_id"] == "pat-alice"


def test_stored_session_service_list_and_delete():
    svc = StoredSessionService()

    async def run():
        a = await svc.create_session(app_name="relay", user_id="u1", state={"k": 1})
        await svc.create_session(app_name="relay", user_id="u2")
        assert [s.id for s in (await svc.list_sessions(app_name="relay", user_id="u1")).sessions] == [a.id]
        assert (await svc.get_session(app_name="relay", user_id="u2", session_id=a.id)) is None
        await svc.delete_session(app_name="relay", user_id="u1", session_id=a.id)
        assert (await svc.get_session(app_name="relay", user_id="u1", session_id=a.id)) is None

    asyncio.run(run())
