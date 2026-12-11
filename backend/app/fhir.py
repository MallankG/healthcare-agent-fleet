"""Scheduling repository: free slots and appointments.

Two implementations with the same methods. `MemoryScheduling` is for tests and
local development. `FhirScheduling` talks FHIR R4 over HTTP (Cloud Healthcare
API, HAPI, or a hospital's own server). Callers enforce ownership and rules;
this layer only guarantees that a slot is never double-booked.
"""
import threading
import uuid
from datetime import datetime

import httpx

from . import clock, config
from .errors import Conflict, NotFound

SERVICE_SYSTEM = config.FHIR_SERVICE_SYSTEM


class MemoryScheduling:
    def __init__(self) -> None:
        self._slots: dict[str, dict] = {}
        self._appts: dict[str, dict] = {}
        self._lock = threading.Lock()

    def load(self, slots: list[dict]) -> None:
        with self._lock:
            self._slots = {s["id"]: dict(s) for s in slots}
            self._appts = {}

    def search(self, service: str | None, location: str | None, after: datetime) -> list[dict]:
        with self._lock:
            found = [
                dict(s)
                for s in self._slots.values()
                if s["status"] == "free"
                and clock.parse(s["start"]) >= after
                and (not service or s["service"] == service)
                and (not location or s["location"] == location)
            ]
        return sorted(found, key=lambda s: s["start"])

    def get_slot(self, slot_id: str) -> dict | None:
        with self._lock:
            s = self._slots.get(slot_id)
            return dict(s) if s else None

    def get_appointment(self, appointment_id: str) -> dict | None:
        with self._lock:
            a = self._appts.get(appointment_id)
            return dict(a) if a else None

    def list_appointments(self, patient_id: str) -> list[dict]:
        with self._lock:
            return sorted(
                (dict(a) for a in self._appts.values() if a["patient_id"] == patient_id),
                key=lambda a: a["start"],
            )

    def upcoming(self, after: datetime, before: datetime) -> list[dict]:
        """Booked appointments starting in [after, before), every patient."""
        with self._lock:
            return sorted(
                (dict(a) for a in self._appts.values()
                 if a["status"] == "booked" and after <= clock.parse(a["start"]) < before),
                key=lambda a: a["start"],
            )

    def _claim(self, slot_id: str) -> dict:
        slot = self._slots.get(slot_id)
        if slot is None:
            raise NotFound(slot_id)
        if slot["status"] != "free":
            raise Conflict("slot is no longer available")
        slot["status"] = "busy"
        return slot

    def _new_appt(self, patient_id: str, slot: dict) -> dict:
        appt = {
            "id": uuid.uuid4().hex,
            "patient_id": patient_id,
            "slot_id": slot["id"],
            "service": slot["service"],
            "location": slot["location"],
            "start": slot["start"],
            "status": "booked",
        }
        self._appts[appt["id"]] = appt
        return dict(appt)

    def book(self, patient_id: str, slot_id: str) -> dict:
        with self._lock:
            return self._new_appt(patient_id, self._claim(slot_id))

    def cancel(self, appointment_id: str) -> dict:
        with self._lock:
            appt = self._appts[appointment_id]
            appt["status"] = "cancelled"
            self._slots[appt["slot_id"]]["status"] = "free"
            return dict(appt)

    def reschedule(self, appointment_id: str, new_slot_id: str) -> dict:
        with self._lock:
            old = self._appts[appointment_id]
            new = self._new_appt(old["patient_id"], self._claim(new_slot_id))
            old["status"] = "cancelled"
            self._slots[old["slot_id"]]["status"] = "free"
            return new


def _google_auth():
    import google.auth
    from google.auth.transport.requests import Request

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-healthcare"])

    def add_token(request: httpx.Request) -> httpx.Request:
        if not creds.valid:
            creds.refresh(Request())
        request.headers["Authorization"] = f"Bearer {creds.token}"
        return request

    return add_token


def _ref_id(reference: str) -> str:
    return reference.rsplit("/", 1)[-1]


def _if_match(res: dict) -> str:
    return f'W/"{res["meta"]["versionId"]}"'


class FhirScheduling:
    def __init__(self, base_url: str, auth=None) -> None:
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/",
            auth=auth,
            timeout=15,
            headers={"Accept": "application/fhir+json", "Content-Type": "application/fhir+json"},
        )

    # -- mapping -----------------------------------------------------------
    @staticmethod
    def _actor(sched: dict, kind: str) -> dict:
        return next((a for a in sched.get("actor", []) if a["reference"].startswith(kind + "/")), {})

    def _slot(self, res: dict, sched: dict) -> dict:
        return {
            "id": res["id"],
            "service": res["serviceType"][0]["coding"][0]["code"],
            "location": self._actor(sched, "Location").get("display", ""),
            "practitioner": self._actor(sched, "Practitioner").get("display", ""),
            "start": res["start"],
            "end": res["end"],
            "status": res["status"],
        }

    @staticmethod
    def _appt(res: dict) -> dict:
        actors = [p["actor"] for p in res.get("participant", []) if "actor" in p]
        patient = next(a for a in actors if a["reference"].startswith("Patient/"))
        location = next((a for a in actors if a["reference"].startswith("Location/")), {})
        return {
            "id": res["id"],
            "patient_id": _ref_id(patient["reference"]),
            "slot_id": _ref_id(res["slot"][0]["reference"]),
            "service": res["serviceType"][0]["coding"][0]["code"],
            "location": location.get("display", ""),
            "start": res["start"],
            "status": "cancelled" if res["status"] == "cancelled" else "booked",
        }

    # -- http --------------------------------------------------------------
    def _read(self, path: str) -> dict | None:
        r = self._http.get(path)
        if r.status_code in (404, 410):
            return None
        r.raise_for_status()
        return r.json()

    def _transaction(self, entries: list[dict]) -> dict:
        r = self._http.post("", json={"resourceType": "Bundle", "type": "transaction", "entry": entries})
        if r.status_code in (409, 412):  # a slot or appointment changed under us
            raise Conflict("slot is no longer available")
        r.raise_for_status()
        return r.json()

    @staticmethod
    def _put(res: dict, **changes) -> dict:
        return {
            "resource": {**res, **changes},
            "request": {"method": "PUT", "url": f"{res['resourceType']}/{res['id']}", "ifMatch": _if_match(res)},
        }

    def _post_appt(self, patient_id: str, slot: dict, sched: dict) -> dict:
        location = self._actor(sched, "Location")
        participants = [{"actor": {"reference": f"Patient/{patient_id}"}, "status": "accepted"}]
        if location:
            participants.append({"actor": location, "status": "accepted"})
        return {
            "fullUrl": f"urn:uuid:{uuid.uuid4()}",
            "resource": {
                "resourceType": "Appointment",
                "status": "booked",
                "serviceType": slot["serviceType"],
                "start": slot["start"],
                "end": slot["end"],
                "slot": [{"reference": f"Slot/{slot['id']}"}],
                "participant": participants,
            },
            "request": {"method": "POST", "url": "Appointment"},
        }

    def _free_slot(self, slot_id: str) -> tuple[dict, dict]:
        slot = self._read(f"Slot/{slot_id}")
        if slot is None:
            raise NotFound(slot_id)
        if slot["status"] != "free":
            raise Conflict("slot is no longer available")
        return slot, self._read(slot["schedule"]["reference"]) or {}

    def _created_appt(self, bundle: dict, index: int) -> dict:
        location = bundle["entry"][index]["response"]["location"]  # Appointment/<id>/_history/1
        appt_id = location.split("Appointment/")[1].split("/")[0]
        return self.get_appointment(appt_id)

    # -- repository --------------------------------------------------------
    def search(self, service: str | None, location: str | None, after: datetime) -> list[dict]:
        params = {
            "status": "free",
            "start": f"ge{after.isoformat(timespec='seconds')}",
            "_include": "Slot:schedule",
            "_sort": "start",
            "_count": "100",
        }
        if service:
            params["service-type"] = f"{SERVICE_SYSTEM}|{service}"
        slots, scheds = [], {}
        # Some servers (HAPI) reuse cached search results for a minute, which
        # would list a slot that was just booked. Booking is still safe (it
        # re-reads the slot and uses If-Match); this only keeps the list fresh.
        fresh = {"Cache-Control": "no-cache"}
        r = self._http.get("Slot", params=params, headers=fresh)
        # ponytail: follows at most 5 pages (500 slots). Narrow by date range
        # in the query before a site has more open slots than that.
        for _ in range(5):
            r.raise_for_status()
            bundle = r.json()
            for e in bundle.get("entry", []):
                res = e["resource"]
                if res["resourceType"] == "Slot":
                    slots.append(res)
                elif res["resourceType"] == "Schedule":
                    scheds[res["id"]] = res
            nxt = next((l["url"] for l in bundle.get("link", []) if l["relation"] == "next"), None)
            if not nxt:
                break
            r = self._http.get(nxt, headers=fresh)
        out = [self._slot(s, scheds.get(_ref_id(s["schedule"]["reference"]), {})) for s in slots]
        return [s for s in out if not location or s["location"] == location]

    def get_slot(self, slot_id: str) -> dict | None:
        res = self._read(f"Slot/{slot_id}")
        if res is None:
            return None
        return self._slot(res, self._read(res["schedule"]["reference"]) or {})

    def get_appointment(self, appointment_id: str) -> dict | None:
        res = self._read(f"Appointment/{appointment_id}")
        return self._appt(res) if res else None

    def list_appointments(self, patient_id: str) -> list[dict]:
        r = self._http.get(
            "Appointment", params={"patient": f"Patient/{patient_id}", "_count": "100"}, headers={"Cache-Control": "no-cache"}
        )
        r.raise_for_status()
        appts = [self._appt(e["resource"]) for e in r.json().get("entry", [])]
        return sorted(appts, key=lambda a: a["start"])

    def upcoming(self, after: datetime, before: datetime) -> list[dict]:
        r = self._http.get(
            "Appointment",
            params=[("status", "booked"), ("date", f"ge{after.isoformat(timespec='seconds')}"),
                    ("date", f"lt{before.isoformat(timespec='seconds')}"), ("_count", "200")],
            headers={"Cache-Control": "no-cache"},
        )
        r.raise_for_status()
        # ponytail: one page (200). Page through `next` links if a site books more than that per day.
        return sorted((self._appt(e["resource"]) for e in r.json().get("entry", [])), key=lambda a: a["start"])

    def book(self, patient_id: str, slot_id: str) -> dict:
        slot, sched = self._free_slot(slot_id)
        # One transaction: the conditional PUT fails the whole bundle if
        # someone else took the slot first, so no appointment is created.
        bundle = self._transaction([self._put(slot, status="busy"), self._post_appt(patient_id, slot, sched)])
        return self._created_appt(bundle, 1)

    def cancel(self, appointment_id: str) -> dict:
        appt = self._read(f"Appointment/{appointment_id}")
        slot = self._read(appt["slot"][0]["reference"])
        self._transaction([self._put(appt, status="cancelled"), self._put(slot, status="free")])
        return self.get_appointment(appointment_id)

    def reschedule(self, appointment_id: str, new_slot_id: str) -> dict:
        old = self._read(f"Appointment/{appointment_id}")
        old_slot = self._read(old["slot"][0]["reference"])
        new_slot, sched = self._free_slot(new_slot_id)
        patient_id = self._appt(old)["patient_id"]
        bundle = self._transaction(
            [
                self._put(new_slot, status="busy"),
                self._post_appt(patient_id, new_slot, sched),
                self._put(old, status="cancelled"),
                self._put(old_slot, status="free"),
            ]
        )
        return self._created_appt(bundle, 1)


def _build():
    if not config.FHIR_BASE_URL:
        return MemoryScheduling()
    if config.FHIR_AUTH == "google":
        auth = _google_auth()
    elif config.FHIR_AUTH == "smart":
        from .smart import SmartAuth

        auth = SmartAuth()
    else:
        auth = None  # FHIR_AUTH=none: local test servers only
    return FhirScheduling(config.FHIR_BASE_URL, auth)


repo = _build()
