"""Confirm the demo story is present through the HTTP API, role by role.
Works against any backend (in-memory dev server, or docker compose with the
FHIR server and Firestore emulator). Standard library only.

    API=http://localhost:8000 python3 scripts/demo_check.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("API", "http://localhost:8000")
failures = []


def call(path, token=None, body=None):
    req = urllib.request.Request(API + path, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or "null")


def tok(sub):
    return call("/dev/login", body={"sub": sub})["token"]


def check(label, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'} {label}{f'  ({detail})' if detail else ''}")
    if not ok:
        failures.append(label)


def booked(sub):
    return [a for a in call("/appointments", tok(sub)) if a["status"] == "booked"]


# Wait for the backend (and the demo load that runs before it serves) to be ready.
for _ in range(100):
    try:
        if call("/healthz") == {"ok": True}:
            break
    except (urllib.error.URLError, ConnectionError, OSError):
        pass
    time.sleep(3)
else:
    sys.exit(f"backend at {API} never became healthy")

# Patients
alice = tok("pat-alice")
check("Alice: cardiology + orthopedics booked", {a["service"] for a in booked("pat-alice")} == {"cardiology", "orthopedics"})
ep = call("/recovery", alice)["episodes"][0]
check("Alice: knee plan, no missed check-ins", ep["plan_id"] == "knee-replacement" and ep["adherence"]["missed"] == 0,
      f"{ep['adherence']['answered']}/{ep['adherence']['total']} answered")
check("Alice: has messages", len(call("/messages", alice)) >= 5)
check("Alice: orthopedics referral", [r["service"] for r in call("/referrals", alice)] == ["orthopedics"])
check("Bob: moved dermatology appointment", [a["service"] for a in booked("pat-bob")] == ["dermatology"])
check("Carol: finished hip plan", call("/recovery", tok("pat-carol"))["episodes"][0]["status"] == "completed")
check("Hana: told a cardiology slot opened", any("has opened" in m["body"] for m in call("/messages", tok("pat-hana"))))
total = sum(len(booked(p)) for p in ["pat-alice", "pat-bob", "pat-carol", "pat-dev", "pat-emeka", "pat-fatima",
                                      "pat-goran", "pat-ines", "pat-jun", "pat-kofi", "pat-lena"])
check("13 or more appointments booked across patients", total >= 13, str(total))

# Clinicians
kim = tok("prac-kim")
check("Dr. Kim: Dev's high-pain escalation waiting", [r["patient_id"] for r in call("/reviews", kim)] == ["pat-dev"])
check("Dr. Nair: Emeka's missed check-ins escalation", [r["payload"]["reasons"] for r in call("/reviews", tok("prac-nair"))] == [["missed check-ins"]])
check("Dr. Osei: Goran's escalation already acknowledged", call("/reviews", tok("prac-osei")) == [])
pts = call("/clinician/patients", kim)
check("Dr. Kim: 6 patients in care", sorted(p["patient_id"] for p in pts) == ["pat-alice", "pat-dev", "pat-elif", "pat-kofi", "pat-maya", "pat-wen"])

# Operations
lee = tok("ops-lee")
reviews = call("/reviews", lee)
waiting = {r["payload"]["item"] for r in reviews if r["kind"] == "purchase_order"}
check("Ops: Kofi's billing dispute waiting", [r["payload"]["bill_id"] for r in reviews if r["kind"] == "bill_dispute"] == ["bill-kofi-1"])
alice_bill = call("/bills", tok("pat-alice"))[0]
check("Alice: an open bill with $417.00 due", alice_bill["status"] == "open" and alice_bill["totals"]["due"] == 417.0)
check("Ops: IV sets and masks waiting for approval", waiting == {"iv-set", "masks-n95"}, ", ".join(sorted(waiting)))
pos = {p["id"]: p["status"] for p in call("/supply", lee)["purchase_orders"]}
check("Ops: gloves received, gauze rejected", pos.get("po-gloves-m-1") == "received" and pos.get("po-gauze-4x4-1") == "rejected")
audit = call("/audit?limit=500", lee)
check("Ops: audit trail", len(audit) >= 60, f"{len(audit)} entries")
check("Ops: all agents online", all(a["enabled"] for a in call("/fleet", lee)))

print(f"\n{'demo data verified' if not failures else f'{len(failures)} check(s) failed'} against {API}")
sys.exit(1 if failures else 0)
