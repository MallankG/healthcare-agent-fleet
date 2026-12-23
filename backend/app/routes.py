"""HTTP API. Routes only translate HTTP to domain calls: every rule lives in
the domain modules. The patient ID is always `p.sub` from the verified token."""
import time

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import approvals, audit, billing, capabilities, config, events, outreach, ratelimit, recovery, scheduling, seed, supply
from .auth import Principal, get_principal, require_role
from .db import db

router = APIRouter()
patient = require_role("patient")
clinician = require_role("clinician")
staff = require_role("clinician", "ops")
ops = require_role("ops")
system = require_role("system")


class SlotRef(BaseModel):
    slot_id: str = Field(max_length=200)


class Waitlist(BaseModel):
    service: str = Field(max_length=100)


class CheckIn(BaseModel):
    pain: int = Field(ge=0, le=10)
    fever: bool
    note: str = Field(default="", max_length=500)


class Decision(BaseModel):
    approve: bool


class StartEpisode(BaseModel):
    patient_id: str = Field(max_length=200)
    plan_id: str = Field(max_length=200)


class Referral(BaseModel):
    patient_id: str = Field(max_length=200)
    service: str = Field(max_length=100)


class Item(BaseModel):
    item: str = Field(max_length=100)


class Receipt(BaseModel):
    po_id: str = Field(max_length=200)


class Flag(BaseModel):
    name: str = Field(max_length=200)
    enabled: bool


@router.get("/healthz")
def healthz():
    return {"ok": True}


@router.get("/me")
def me(p: Principal = Depends(get_principal)):
    return {"sub": p.sub, "role": p.role}


@router.get("/messages")
def messages(p: Principal = Depends(get_principal)):
    own = outreach.inbox(p.sub)
    shared = outreach.inbox(f"role:{p.role}") if p.role != "patient" else []
    return sorted(own + shared, key=lambda m: m["at"], reverse=True)


# -- patient ---------------------------------------------------------------
@router.get("/slots")
def slots(service: str | None = None, location: str | None = None, _: Principal = Depends(patient)):
    return scheduling.search_slots(service, location)


@router.get("/appointments")
def my_appointments(p: Principal = Depends(patient)):
    return scheduling.list_appointments(p.sub, p.actor)


@router.post("/appointments", status_code=201)
def book(body: SlotRef, p: Principal = Depends(patient)):
    return scheduling.book(p.sub, body.slot_id, p.actor)


@router.delete("/appointments/{appointment_id}")
def cancel(appointment_id: str, p: Principal = Depends(patient)):
    return scheduling.cancel(p.sub, appointment_id, p.actor)


@router.post("/appointments/{appointment_id}/reschedule")
def reschedule(appointment_id: str, body: SlotRef, p: Principal = Depends(patient)):
    return scheduling.reschedule(p.sub, appointment_id, body.slot_id, p.actor)


@router.get("/services")
def services(_: Principal = Depends(get_principal)):
    return scheduling.services()


@router.get("/referrals")
def my_referrals(p: Principal = Depends(patient)):
    return scheduling.referrals_for(p.sub)


@router.post("/waitlist", status_code=201)
def waitlist(body: Waitlist, p: Principal = Depends(patient)):
    return scheduling.join_waitlist(p.sub, body.service, p.actor)


@router.get("/recovery")
def my_recovery(p: Principal = Depends(patient)):
    return recovery.episode_view(p.sub, p.actor)


@router.post("/recovery/checkins")
def checkin(body: CheckIn, p: Principal = Depends(patient)):
    return recovery.check_in(p.sub, body.model_dump(), p.actor)


@router.get("/bills")
def my_bills(p: Principal = Depends(patient)):
    return billing.list_bills(p.sub, p.actor)


@router.post("/bills/{bill_id}/check")
def check_bill(bill_id: str, p: Principal = Depends(patient)):
    return billing.request_check(p.sub, bill_id, p.actor)


class ChatTurn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=200)


@router.post("/chat")
async def chat_turn(body: ChatTurn, p: Principal = Depends(patient)):
    from . import chat  # needs the `agent` extra

    ratelimit.check(f"chat:{p.sub}", config.CHAT_LIMIT_PER_MIN)
    return await chat.turn(p.sub, body.message, body.session_id)


# -- clinician ---------------------------------------------------------------
@router.get("/plans")
def plans(_: Principal = Depends(clinician)):
    return db.query("plans")


@router.get("/clinician/patients")
def clinician_patients(p: Principal = Depends(clinician)):
    return recovery.my_patients(p)


@router.get("/clinician/patients/{patient_id}/recovery")
def clinician_patient_recovery(patient_id: str, p: Principal = Depends(clinician)):
    recovery.require_in_care(p, patient_id)
    return recovery.episode_view(patient_id, p.actor)


@router.post("/clinician/referrals", status_code=201)
def refer(body: Referral, p: Principal = Depends(clinician)):
    recovery.require_in_care(p, body.patient_id)
    return scheduling.refer(p.sub, p.actor, body.patient_id, body.service)


@router.post("/clinician/episodes", status_code=201)
def start_episode(body: StartEpisode, p: Principal = Depends(clinician)):
    return recovery.start_episode(p, body.patient_id, body.plan_id)


@router.post("/clinician/episodes/{episode_id}/close")
def close_episode(episode_id: str, p: Principal = Depends(clinician)):
    return recovery.close_episode(p, episode_id)


# -- reviews (clinician + ops) ----------------------------------------------
@router.get("/reviews")
def reviews(p: Principal = Depends(staff)):
    return approvals.pending_for(p)


@router.post("/reviews/{review_id}/decision")
def decide(review_id: str, body: Decision, p: Principal = Depends(staff)):
    return approvals.decide(review_id, p, body.approve)


# -- ops -----------------------------------------------------------------
@router.get("/supply")
def supply_overview(_: Principal = Depends(ops)):
    return supply.overview()


@router.post("/supply/replenishment")
def replenish(body: Item, p: Principal = Depends(ops)):
    return supply.replenish(body.item, requested_by=p.actor)


@router.post("/supply/receipts")
def receive(body: Receipt, p: Principal = Depends(ops)):
    return supply.receive(body.po_id, p.actor)


@router.get("/fleet")
def fleet(_: Principal = Depends(ops)):
    return capabilities.fleet()


@router.post("/fleet/flags")
def set_flag(body: Flag, p: Principal = Depends(ops)):
    known = {c["name"] for a in capabilities.fleet() for c in a["capabilities"]} | {
        f"agent:{a['agent']}" for a in capabilities.fleet()
    }
    if body.name not in known:
        raise HTTPException(404, "unknown capability or agent")
    capabilities.set_enabled(body.name, body.enabled)
    audit.record(p.actor, "fleet.enable" if body.enabled else "fleet.disable", f"flags/{body.name}")
    return capabilities.fleet()


@router.get("/audit")
def audit_log(limit: int = 100, p: Principal = Depends(ops)):
    audit.record(p.actor, "audit.read", "audit")
    # ponytail: loads the collection and sorts in memory. Add an ordered,
    # paginated query (and export to BigQuery) before the log is large.
    return sorted(db.query("audit"), key=lambda e: e["at"], reverse=True)[: max(1, min(limit, 500))]


# -- internal (Cloud Scheduler, Pub/Sub push) -------------------------------
def run_tick() -> dict:
    if not config.WORKERS_ENABLED:
        return {"workers_enabled": False}
    return {
        "episodes_due": recovery.tick(),
        "decisions_reapplied": approvals.reconcile(),
        "reviews_overdue": recovery.remind_overdue_reviews(),
        "supply_cases": supply.scheduled_check(),
        "visit_reminders": scheduling.remind_upcoming(),
    }


@router.post("/internal/tick")
def tick(_: Principal = Depends(system)):
    return run_tick()


@router.post("/internal/events", status_code=204)
async def push(request: Request, _: Principal = Depends(system)):
    events.handle(events.decode_push(await request.json()))  # an exception => 500 => Pub/Sub retries


# -- development sign-in ---------------------------------------------------
if config.AUTH_MODE == "dev":

    class Login(BaseModel):
        sub: str

    @router.get("/dev/users")
    def dev_users():
        return seed.USERS

    @router.post("/dev/login")
    def dev_login(body: Login):
        user = next((u for u in seed.USERS if u["sub"] == body.sub), None)
        if user is None:
            raise HTTPException(404, "unknown synthetic user")
        token = jwt.encode(
            {"sub": user["sub"], "role": user["role"], "exp": int(time.time()) + 3600},
            config.AUTH_JWT_SECRET,
            algorithm="HS256",
        )
        return {"token": token, **user}
