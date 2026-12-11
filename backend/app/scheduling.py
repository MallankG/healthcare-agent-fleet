"""Deterministic scheduling rules. The agent may call these, but it cannot
change them: ownership and booking rules are enforced here, not in a prompt.

Every function takes the patient ID resolved from the verified token and an
`actor` string for the audit log ("patient:<id>" or "agent:<name>/<id>").
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

from . import audit, clock, config, events, outreach
from .db import db
from .errors import Conflict, NotFound, RuleViolation
from .fhir import repo

MIN_NOTICE = timedelta(hours=2)


def _local(iso: str) -> str:
    """A slot time on the clinic's clock, for messages people read."""
    t = clock.parse(iso).astimezone(ZoneInfo(config.SITE_TZ))
    return f"{t:%A %-d %B} at {t:%-I:%M %p}"


def search_slots(service: str | None = None, location: str | None = None) -> list[dict]:
    return repo.search(service or None, location or None, clock.now() + MIN_NOTICE)


def list_appointments(patient_id: str, actor: str) -> list[dict]:
    audit.record(actor, "appointment.list", f"patients/{patient_id}")
    return repo.list_appointments(patient_id)


def _bookable(slot_id: str, patient_id: str) -> dict:
    slot = repo.get_slot(slot_id)
    if slot is None:
        raise NotFound(slot_id)
    if clock.parse(slot["start"]) < clock.now() + MIN_NOTICE:
        raise RuleViolation("appointments must be booked at least 2 hours ahead")
    rules = db.get("services", slot["service"]) or {}
    if rules.get("requires_referral") and not has_referral(patient_id, slot["service"]):
        raise RuleViolation(f"{slot['service']} needs a referral from your care team before you can book it")
    return slot


def has_referral(patient_id: str, service: str) -> bool:
    ref = db.get("referrals", f"{patient_id}-{service}")
    return bool(ref) and ref["status"] == "active"


def refer(clinician_sub: str, actor: str, patient_id: str, service: str) -> dict:
    """A clinician in the patient's care team allows the patient to book a referral-only service."""
    rules = db.get("services", service)
    if rules is None:
        raise NotFound(service)
    ref = db.set("referrals", f"{patient_id}-{service}",
                 {"patient_id": patient_id, "service": service, "by": clinician_sub, "at": clock.iso(), "status": "active"})
    audit.record(actor, "referral.create", f"referrals/{ref['id']}")
    outreach.send(f"referred-{ref['id']}-{ref['at']}", patient_id,
                  f"Your care team has referred you to {service}. You can now book it in the portal.")
    return ref


def services() -> list[dict]:
    return sorted(db.query("services"), key=lambda s: s["id"])


def referrals_for(patient_id: str) -> list[dict]:
    return db.query("referrals", {"patient_id": patient_id, "status": "active"})


REMIND_AHEAD = timedelta(hours=24)


def remind_upcoming() -> int:
    """Message each patient once, in the 24 hours before a visit. Idempotent per appointment."""
    sent = 0
    for appt in repo.upcoming(clock.now(), clock.now() + REMIND_AHEAD):
        sent += outreach.send(
            f"visit-reminder-{appt['id']}",
            appt["patient_id"],
            f"Reminder: your {appt['service']} appointment at {appt['location']} is {_local(appt['start'])}. "
            "Need to change it? Use the portal or ask the assistant.",
        )
    return sent


def _owned(patient_id: str, appointment_id: str) -> dict:
    appt = repo.get_appointment(appointment_id)
    # Same error for "missing" and "not yours": never reveal that another
    # patient's appointment exists.
    if appt is None or appt["patient_id"] != patient_id:
        raise NotFound(appointment_id)
    if appt["status"] == "cancelled":
        raise Conflict("appointment is already cancelled")
    return appt


def book(patient_id: str, slot_id: str, actor: str, version: str | None = None) -> dict:
    _bookable(slot_id, patient_id)
    appt = repo.book(patient_id, slot_id)
    audit.record(actor, "appointment.book", f"appointments/{appt['id']}", version=version)
    outreach.send(
        f"booked-{appt['id']}",
        patient_id,
        f"Your {appt['service']} appointment at {appt['location']} is booked for {_local(appt['start'])}. "
        "You can change or cancel it in the portal.",
    )
    return appt


def cancel(patient_id: str, appointment_id: str, actor: str, version: str | None = None) -> dict:
    old = _owned(patient_id, appointment_id)
    appt = repo.cancel(appointment_id)
    audit.record(actor, "appointment.cancel", f"appointments/{appointment_id}", version=version)
    events.publish("slot.freed", key=f"freed-{appointment_id}", slot_id=old["slot_id"])
    return appt


def reschedule(patient_id: str, appointment_id: str, new_slot_id: str, actor: str, version: str | None = None) -> dict:
    old = _owned(patient_id, appointment_id)
    _bookable(new_slot_id, patient_id)
    appt = repo.reschedule(appointment_id, new_slot_id)
    audit.record(actor, "appointment.reschedule", f"appointments/{appointment_id}", version=version)
    events.publish("slot.freed", key=f"freed-{appointment_id}", slot_id=old["slot_id"])
    return appt


def join_waitlist(patient_id: str, service: str, actor: str) -> dict:
    entry = {"patient_id": patient_id, "service": service, "status": "waiting", "at": clock.iso()}
    try:
        entry = db.create("waitlist", f"{patient_id}-{service}", entry)
    except Conflict:
        entry = db.update("waitlist", f"{patient_id}-{service}", lambda e: {**e, "status": "waiting"})
    audit.record(actor, "waitlist.join", f"waitlist/{entry['id']}")
    return entry


@events.on("slot.freed")
def _offer_freed_slot(key: str, slot_id: str) -> None:
    """Tell the longest-waiting patient for that service. It does not book for
    them: the patient still chooses."""
    slot = repo.get_slot(slot_id)
    if slot is None or slot["status"] != "free":
        return
    waiting = sorted(db.query("waitlist", {"service": slot["service"], "status": "waiting"}), key=lambda e: e["at"])
    if not waiting:
        return
    entry = waiting[0]
    outreach.send(
        f"offer-{key}",
        entry["patient_id"],
        f"A {slot['service']} appointment has opened at {slot['location']} on {_local(slot['start'])}. "
        "Open the portal to book it. It is not held for you.",
    )
    db.update("waitlist", entry["id"], lambda e: {**e, "status": "offered"})
