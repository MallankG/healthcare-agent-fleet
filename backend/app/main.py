from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from . import approvals, scheduling, store, workflows
from .auth import Principal, require_role
from .capabilities import registered

app = FastAPI(title="Hygieia", version="0.1.0")

patient = require_role("patient")
reviewer = require_role("clinician", "ops")
ops = require_role("ops")


class BookRequest(BaseModel):
    slot_id: str


class CheckIn(BaseModel):
    pain: int = Field(ge=0, le=10)
    fever: bool


class Decision(BaseModel):
    approve: bool


class Replenish(BaseModel):
    item: str


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/slots")
def slots(service: str | None = None, location: str | None = None, _: Principal = Depends(patient)):
    return scheduling.search_slots(service, location)


@app.get("/appointments")
def my_appointments(p: Principal = Depends(patient)):
    return scheduling.list_appointments(p.sub)


@app.post("/appointments", status_code=201)
def book(body: BookRequest, p: Principal = Depends(patient)):
    try:
        return scheduling.book(p.sub, body.slot_id)
    except scheduling.NotFound:
        raise HTTPException(404, "slot not found")
    except scheduling.Conflict as e:
        raise HTTPException(409, str(e))


@app.delete("/appointments/{appointment_id}")
def cancel(appointment_id: str, p: Principal = Depends(patient)):
    try:
        return scheduling.cancel(p.sub, appointment_id)
    except scheduling.NotFound:
        raise HTTPException(404, "appointment not found")
    except scheduling.Conflict as e:
        raise HTTPException(409, str(e))


@app.post("/recovery/checkins")
def checkin(body: CheckIn, p: Principal = Depends(patient)):
    return workflows.recovery_checkin(p.sub, body.pain, body.fever)


@app.get("/reviews")
def reviews(p: Principal = Depends(reviewer)):
    return approvals.pending_for(p.role)


@app.post("/reviews/{review_id}/decision")
def decide(review_id: str, body: Decision, p: Principal = Depends(reviewer)):
    try:
        return approvals.decide(review_id, p, body.approve)
    except approvals.NotAllowed:
        raise HTTPException(404, "review not found or not yours to decide")


@app.post("/supply/replenishment")
def replenish(body: Replenish, _: Principal = Depends(ops)):
    if body.item not in store.stock:
        raise HTTPException(404, "unknown item")
    return workflows.replenish(body.item)


@app.get("/fleet/capabilities")
def fleet(_: Principal = Depends(ops)):
    return registered()
