"""Deterministic scheduling rules. The agent may call these, but it cannot
change them: ownership and slot state are enforced here, not in a prompt."""
import threading

from . import store


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


# ponytail: one global lock. With the FHIR store this becomes a conditional
# update (If-Match on the Slot's ETag) so it holds across instances.
_lock = threading.Lock()


def search_slots(service: str | None = None, location: str | None = None) -> list[dict]:
    return [
        s
        for s in store.slots.values()
        if s["status"] == "free"
        and (not service or s["service"] == service)
        and (not location or s["location"] == location)
    ]


def list_appointments(patient_id: str) -> list[dict]:
    return [a for a in store.appointments.values() if a["patient_id"] == patient_id]


def book(patient_id: str, slot_id: str) -> dict:
    with _lock:
        slot = store.slots.get(slot_id)
        if slot is None:
            raise NotFound(slot_id)
        if slot["status"] != "free":
            raise Conflict("slot is no longer available")
        slot["status"] = "busy"
        appt = {
            "id": store.new_id("appt"),
            "patient_id": patient_id,
            "slot_id": slot_id,
            "status": "booked",
        }
        store.appointments[appt["id"]] = appt
        return appt


def cancel(patient_id: str, appointment_id: str) -> dict:
    with _lock:
        appt = store.appointments.get(appointment_id)
        # Same error for "missing" and "not yours": do not reveal that another
        # patient's appointment exists.
        if appt is None or appt["patient_id"] != patient_id:
            raise NotFound(appointment_id)
        if appt["status"] == "cancelled":
            raise Conflict("already cancelled")
        appt["status"] = "cancelled"
        store.slots[appt["slot_id"]]["status"] = "free"
        return appt
