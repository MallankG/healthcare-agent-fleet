"""Synthetic data. Everything here is invented; no real people or sites.

    python -m app.seed          # load documents (plans, stock, care teams) into the configured db
    python -m app.seed fhir     # PUT FHIR resources with stable IDs to FHIR_BASE_URL
"""
import sys
from datetime import datetime, timedelta, timezone

from zoneinfo import ZoneInfo

from . import clock, config
from .db import db
from .fhir import SERVICE_SYSTEM, repo

LOCATIONS = {"loc-main": "Main Clinic", "loc-north": "North Campus", "loc-east": "East Pavilion"}
PRACTITIONERS = {
    "prac-kim": ("Dr. Kim (synthetic)", "cardiology", "loc-main"),
    "prac-osei": ("Dr. Osei (synthetic)", "orthopedics", "loc-main"),
    "prac-ruiz": ("Dr. Ruiz (synthetic)", "physiotherapy", "loc-north"),
    "prac-chen": ("Dr. Chen (synthetic)", "dermatology", "loc-east"),
    "prac-nair": ("Dr. Nair (synthetic)", "general-medicine", "loc-north"),
    "prac-haddad": ("Dr. Haddad (synthetic)", "cardiology", "loc-east"),
}
PATIENTS = {f"pat-{n}": f"{n.title()} Synthetic" for n in ["alice", "bob", "carol", "dev", "emeka", "fatima", "goran", "hana", "ines", "jun", "kofi", "lena"]}
OPS = {"ops-lee": "Lee (ops, synthetic)", "ops-mora": "Mora (ops, synthetic)"}
USERS = (
    [{"sub": s, "role": "patient", "name": n} for s, n in PATIENTS.items()]
    + [{"sub": s, "role": "clinician", "name": v[0]} for s, v in PRACTITIONERS.items()]
    + [{"sub": s, "role": "ops", "name": n} for s, n in OPS.items()]
)
CARE_TEAMS = {
    "pat-alice": ["prac-kim", "prac-osei"],
    "pat-bob": ["prac-osei"],
    "pat-carol": ["prac-ruiz"],
    "pat-dev": ["prac-kim"],
    "pat-emeka": ["prac-nair"],
    "pat-fatima": ["prac-chen"],
    "pat-goran": ["prac-osei", "prac-ruiz"],
    "pat-hana": ["prac-haddad"],
    "pat-ines": ["prac-nair"],
    "pat-jun": ["prac-chen"],
    "pat-kofi": ["prac-kim", "prac-haddad"],
    "pat-lena": ["prac-ruiz"],
}
PLANS = {
    "knee-replacement": {
        "name": "Knee replacement follow-up",
        "version": 1,
        "approved_by": None,  # SYNTHETIC: not clinically reviewed. Must be signed off before real use.
        "interval_hours": 24,
        "checkins": 7,
        "max_misses": 2,
        "rules": [
            {"field": "pain", "op": ">=", "value": 8, "reason": "pain score 8 or higher"},
            {"field": "fever", "op": "==", "value": True, "reason": "fever reported"},
        ],
    },
    "hip-replacement": {
        "name": "Hip replacement follow-up",
        "version": 1,
        "approved_by": None,  # SYNTHETIC: not clinically reviewed.
        "interval_hours": 24,
        "checkins": 10,
        "max_misses": 2,
        "rules": [
            {"field": "pain", "op": ">=", "value": 8, "reason": "pain score 8 or higher"},
            {"field": "fever", "op": "==", "value": True, "reason": "fever reported"},
        ],
    },
    "cardiac-stent": {
        "name": "Cardiac stent recovery",
        "version": 1,
        "approved_by": None,  # SYNTHETIC: not clinically reviewed.
        "interval_hours": 24,
        "checkins": 5,
        "max_misses": 2,
        "rules": [
            {"field": "pain", "op": ">=", "value": 7, "reason": "pain score 7 or higher"},
            {"field": "fever", "op": "==", "value": True, "reason": "fever reported"},
        ],
    },
}
STOCK = {
    "gloves-m": {"on_hand": 40, "on_order": 0, "reorder_point": 100, "reorder_qty": 500, "max_unit_price": 0.20},
    "saline-1l": {"on_hand": 300, "on_order": 0, "reorder_point": 100, "reorder_qty": 200, "max_unit_price": 3.00},
    "syringe-5ml": {"on_hand": 900, "on_order": 0, "reorder_point": 400, "reorder_qty": 1000, "max_unit_price": 0.50},
    "iv-set": {"on_hand": 20, "on_order": 0, "reorder_point": 60, "reorder_qty": 400, "max_unit_price": 15.00},
    "masks-n95": {"on_hand": 150, "on_order": 0, "reorder_point": 300, "reorder_qty": 1000, "max_unit_price": 1.20},
    "gauze-4x4": {"on_hand": 90, "on_order": 0, "reorder_point": 200, "reorder_qty": 600, "max_unit_price": 0.15},
    "alcohol-swab": {"on_hand": 2400, "on_order": 0, "reorder_point": 1000, "reorder_qty": 3000, "max_unit_price": 0.03},
    "wound-dressing": {"on_hand": 140, "on_order": 0, "reorder_point": 80, "reorder_qty": 200, "max_unit_price": 2.50},
}


def slots(start: datetime, days: int = 7) -> list[dict]:
    """6 practitioners x 7 days x 2 times = 84 slots, with stable IDs."""
    # 10:00 and 14:00 on the clinic's wall clock, stored as UTC.
    day0 = start.astimezone(ZoneInfo(config.SITE_TZ)).replace(hour=0, minute=0, second=0, microsecond=0)
    out = []
    for d in range(1, days + 1):
        for prac, (name, service, loc) in PRACTITIONERS.items():
            for hour in (10, 14):
                begin = day0 + timedelta(days=d, hours=hour)
                out.append(
                    {
                        "id": f"slot-{prac}-{begin:%Y%m%d}-{hour}",
                        "service": service,
                        "location": LOCATIONS[loc],
                        "practitioner": name,
                        "start": begin.astimezone(timezone.utc).isoformat(),
                        "end": (begin + timedelta(minutes=30)).astimezone(timezone.utc).isoformat(),
                        "status": "free",
                        "schedule": f"sched-{prac}",
                    }
                )
    return out


# Booking rules per service. Referral-only services need a clinician referral first.
SERVICES = {
    "cardiology": {"requires_referral": False},
    "orthopedics": {"requires_referral": True},
    "physiotherapy": {"requires_referral": False},
    "dermatology": {"requires_referral": False},
    "general-medicine": {"requires_referral": False},
}


def documents() -> None:
    for service, rules in SERVICES.items():
        db.set("services", service, rules)
    for pid, clinicians in CARE_TEAMS.items():
        db.set("care_teams", pid, {"clinicians": clinicians})
    for plan_id, plan in PLANS.items():
        db.set("plans", plan_id, plan)
    for item, s in STOCK.items():
        db.set("stock", item, s)


def memory() -> None:
    """Reset in-memory stores to the synthetic baseline (tests, local dev)."""
    db.clear()
    documents()
    repo.load(slots(clock.now()))


def fhir_resources(start: datetime) -> list[dict]:
    res: list[dict] = []
    for pid, name in PATIENTS.items():
        res.append({"resourceType": "Patient", "id": pid, "name": [{"text": name}]})
    for lid, name in LOCATIONS.items():
        res.append({"resourceType": "Location", "id": lid, "name": name})
    for prac, (name, service, loc) in PRACTITIONERS.items():
        res.append({"resourceType": "Practitioner", "id": prac, "name": [{"text": name}]})
        res.append(
            {
                "resourceType": "Schedule",
                "id": f"sched-{prac}",
                "active": True,
                "actor": [
                    {"reference": f"Practitioner/{prac}", "display": name},
                    {"reference": f"Location/{loc}", "display": LOCATIONS[loc]},
                ],
            }
        )
    for service in sorted({v[1] for v in PRACTITIONERS.values()}):
        res.append({"resourceType": "HealthcareService", "id": f"svc-{service}", "name": service})
    for s in slots(start):
        res.append(
            {
                "resourceType": "Slot",
                "id": s["id"],
                "schedule": {"reference": f"Schedule/{s['schedule']}"},
                "status": "free",
                "start": s["start"],
                "end": s["end"],
                "serviceType": [{"coding": [{"system": SERVICE_SYSTEM, "code": s["service"]}]}],
            }
        )
    return res


def fhir(http) -> int:
    """PUT every resource by ID: re-runnable, and no bundle reference ordering to get wrong."""
    resources = fhir_resources(datetime.now(timezone.utc))
    for r in resources:
        http.put(f"{r['resourceType']}/{r['id']}", json=r).raise_for_status()
    return len(resources)


if __name__ == "__main__":
    if sys.argv[1:] == ["fhir"]:
        print(f"wrote {fhir(repo._http)} FHIR resources")
    else:
        documents()
        print("wrote plans, stock and care teams")
