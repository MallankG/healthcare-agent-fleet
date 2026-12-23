"""Demo data: a believable two weeks of hospital activity, made by running the
real application code (so audit entries, messages and escalations are genuine
side effects, not hand-written rows). Synthetic people only.

    python -m app.demo        # load into the configured stores (after app.seed)
    DEMO_DATA=true uvicorn …  # in-memory dev server loads it at startup

Loading twice does nothing the second time (a marker document guards it).
Recovery history is simulated by moving the app's clock back in time; slots
and appointments use the real clock, because the scheduling store only has
future slots.
"""
from datetime import timedelta

from . import approvals, billing, clock, config, recovery, scheduling, seed, supply
from .auth import Principal
from .db import db
from .errors import Conflict
from .fhir import repo

MARKER = ("meta", "demo-data")

KIM = Principal("prac-kim", "clinician")
OSEI = Principal("prac-osei", "clinician")
RUIZ = Principal("prac-ruiz", "clinician")
CHEN = Principal("prac-chen", "clinician")
NAIR = Principal("prac-nair", "clinician")
HADDAD = Principal("prac-haddad", "clinician")
ADEYEMI = Principal("prac-adeyemi", "clinician")
LEE = Principal("ops-lee", "ops")
MORA = Principal("ops-mora", "ops")

# --- recovery story -----------------------------------------------------------
# (hours before now, action). Episodes start on the hour; check-ins land inside
# their daily window. Comments say what each patient's story shows on screen.
CHECKIN = "checkin"
START = "start"
ACK = "ack"


def _steady(s: list, by: Principal, patient: str, plan: str, days_ago: int, pains: list[int]) -> None:
    """A plan started `days_ago` days ago with one calm check-in per day."""
    s.append((days_ago * 24, START, {"by": by, "patient": patient, "plan": plan}))
    for d, pain in enumerate(pains):
        s.append((days_ago * 24 - d * 24 - 3, CHECKIN, {"patient": patient, "pain": pain, "fever": False}))


def _recovery_story() -> list[tuple[float, str, dict]]:
    s = []
    # Quiet, ordinary recoveries: what most of a clinician's list looks like.
    _steady(s, RUIZ, "pat-beatriz", "knee-replacement", 9, [6, 5, 5, 4, 3, 3, 2])  # finished her plan
    _steady(s, ADEYEMI, "pat-rosa", "hip-replacement", 8, [6, 6, 5, 5, 4, 4, 3, 3])
    _steady(s, ADEYEMI, "pat-nico", "knee-replacement", 5, [5, 5, 4, 4, 3])
    _steady(s, HADDAD, "pat-tara", "cardiac-stent", 2, [3, 2])
    # Carol: hip replacement 12 days ago, answered every day -> completed plan.
    s.append((12 * 24, START, {"by": RUIZ, "patient": "pat-carol", "plan": "hip-replacement"}))
    for d, pain in enumerate([6, 6, 5, 5, 4, 4, 3, 3, 2, 2]):
        s.append((12 * 24 - d * 24 - 3, CHECKIN, {"patient": "pat-carol", "pain": pain, "fever": False}))
    # Goran: hip replacement 6 days ago; a fever on day 3 escalated and Dr. Osei acknowledged it.
    s.append((6 * 24, START, {"by": OSEI, "patient": "pat-goran", "plan": "hip-replacement"}))
    for d, (pain, fever) in enumerate([(5, False), (5, False), (6, True), (4, False), (4, False), (3, False)]):
        s.append((6 * 24 - d * 24 - 4, CHECKIN, {"patient": "pat-goran", "pain": pain, "fever": fever,
                                                  "note": "Felt hot and shivery this evening" if fever else ""}))
    s.append((6 * 24 - 2 * 24 - 6, ACK, {"by": OSEI, "patient": "pat-goran"}))  # two hours after the fever check-in
    # Alice: knee replacement 4 days ago, steady improvement, perfect adherence.
    s.append((4 * 24, START, {"by": KIM, "patient": "pat-alice", "plan": "knee-replacement"}))
    for d, pain in enumerate([6, 5, 4, 3]):
        s.append((4 * 24 - d * 24 - 2, CHECKIN, {"patient": "pat-alice", "pain": pain, "fever": False}))
    # Emeka: cardiac stent 3 days ago; answered day 1, then went quiet -> one missed-check-in escalation to Dr. Nair.
    s.append((3 * 24, START, {"by": NAIR, "patient": "pat-emeka", "plan": "cardiac-stent"}))
    s.append((3 * 24 - 3, CHECKIN, {"patient": "pat-emeka", "pain": 3, "fever": False}))
    # Dev: knee replacement 3 days ago; pain jumped to 9 with fever last night -> pending escalation for Dr. Kim.
    s.append((3 * 24, START, {"by": KIM, "patient": "pat-dev", "plan": "knee-replacement"}))
    s.append((3 * 24 - 2, CHECKIN, {"patient": "pat-dev", "pain": 6, "fever": False}))
    s.append((2 * 24 - 2, CHECKIN, {"patient": "pat-dev", "pain": 7, "fever": False, "note": "Sore after physio"}))
    s.append((1 * 24 - 10, CHECKIN, {"patient": "pat-dev", "pain": 9, "fever": True, "note": "Knee is very swollen and warm tonight"}))
    # Fatima: knee replacement started yesterday, first check-in fine.
    s.append((1 * 24, START, {"by": CHEN, "patient": "pat-fatima", "plan": "knee-replacement"}))
    s.append((1 * 24 - 5, CHECKIN, {"patient": "pat-fatima", "pain": 4, "fever": False}))
    return s


def _simulate_recovery(now) -> None:
    story = _recovery_story()
    earliest = max(h for h, _, _ in story)
    # Ticks every 6 hours drive the daily check-in messages and missed-check-in escalations.
    points = {round(h, 2) for h, _, _ in story} | {float(h) for h in range(0, int(earliest) + 1, 6)}
    for hours_ago in sorted(points, reverse=True):
        clock.freeze(now - timedelta(hours=hours_ago))
        recovery.tick()
        for h, kind, a in story:
            if round(h, 2) != hours_ago:
                continue
            if kind == START:
                recovery.start_episode(a["by"], a["patient"], a["plan"])
            elif kind == CHECKIN:
                answers = {"pain": a["pain"], "fever": a["fever"], "note": a.get("note", "")}
                recovery.check_in(a["patient"], answers, f"patient:{a['patient']}")
            elif kind == ACK:
                for r in approvals.pending_for(a["by"]):
                    if r["patient_id"] == a["patient"]:
                        approvals.decide(r["id"], a["by"], True)
    clock.freeze(now)
    recovery.tick()


# --- appointments ---------------------------------------------------------------
def _slot(prac: str, nth: int) -> dict:
    """The nth free future slot of a practitioner (stable ordering by start time)."""
    free = [s for s in repo.search(None, None, clock.now() + scheduling.MIN_NOTICE) if s["id"].startswith(f"slot-{prac}-")]
    return free[nth]


def _book(patient: str, prac: str, nth: int) -> dict:
    return scheduling.book(patient, _slot(prac, nth)["id"], f"patient:{patient}")


def _appointments() -> None:
    scheduling.refer("prac-osei", "clinician:prac-osei", "pat-alice", "orthopedics")
    scheduling.refer("prac-osei", "clinician:prac-osei", "pat-goran", "orthopedics")
    _book("pat-alice", "prac-kim", 0)          # cardiology check, tomorrow morning
    _book("pat-alice", "prac-osei", 1)         # orthopedics follow-up, after the referral
    _book("pat-goran", "prac-osei", 3)
    _book("pat-carol", "prac-ruiz", 0)         # physiotherapy after her finished plan
    _book("pat-carol", "prac-ruiz", 4)
    bob = _book("pat-bob", "prac-chen", 0)     # dermatology, then moved to a later day
    scheduling.reschedule("pat-bob", bob["id"], _slot("prac-chen", 2)["id"], "patient:pat-bob")
    _book("pat-dev", "prac-kim", 1)
    _book("pat-emeka", "prac-nair", 0)
    _book("pat-fatima", "prac-chen", 1)
    _book("pat-ines", "prac-nair", 2)
    _book("pat-jun", "prac-chen", 3)
    _book("pat-kofi", "prac-haddad", 0)
    _book("pat-lena", "prac-ruiz", 2)
    # Hana waits for cardiology; Kofi cancels a second Haddad visit, so Hana is told a slot opened.
    scheduling.join_waitlist("pat-hana", "cardiology", "patient:pat-hana")
    scheduling.join_waitlist("pat-jun", "dermatology", "patient:pat-jun")
    spare = _book("pat-kofi", "prac-haddad", 1)
    scheduling.cancel("pat-kofi", spare["id"], "patient:pat-kofi")
    # Everyone else: a full clinic week. Each patient sees the people on their care team.
    for i, pid in enumerate(list(seed.PATIENTS)[12:]):
        for k, prac in enumerate(seed.CARE_TEAMS[pid]):
            service = seed.PRACTITIONERS[prac][1]
            if seed.SERVICES[service]["requires_referral"]:
                scheduling.refer(prac, f"clinician:{prac}", pid, service)
            _book(pid, prac, (i * 5 + k * 11) % 40)


# --- supply ------------------------------------------------------------------------
def _supply() -> None:
    # Gloves: full cycle. Drafted by Lee, approved by Mora, sent, then received.
    gloves = supply.replenish("gloves-m", requested_by=LEE.actor)["case"]
    approvals.decide(gloves["review_id"], MORA, True)
    supply.receive(gloves["po_id"], LEE.actor)
    # IV sets: $5,600 needs two approvers; Mora has approved, a second person is still needed.
    iv = supply.replenish("iv-set", requested_by=LEE.actor)["case"]
    approvals.decide(iv["review_id"], MORA, True)
    # Gauze: drafted by Mora, rejected by Lee (bad timing), case closed.
    gauze = supply.replenish("gauze-4x4", requested_by=MORA.actor)["case"]
    approvals.decide(gauze["review_id"], LEE, False)
    # Masks: the scheduled check found them low and drafted an order as "system"; waiting for ops.
    supply.replenish("masks-n95", requested_by="system")
    # Suture kits: last week's full cycle. Sanitizer: approved and on its way.
    sutures = supply.replenish("suture-kit", requested_by=MORA.actor)["case"]
    approvals.decide(sutures["review_id"], LEE, True)
    supply.receive(sutures["po_id"], MORA.actor)
    sanitizer = supply.replenish("sanitizer-500ml", requested_by="system")["case"]
    approvals.decide(sanitizer["review_id"], MORA, True)


PPO = {"name": "Synthetic Health PPO", "covers": 0.8}
SELF_PAY = {"name": "Self-pay", "covers": 0.0}


def _bills() -> None:
    def day(n: int) -> str:
        return (clock.now() - timedelta(days=n)).date().isoformat()

    def line(code: str, days_ago: int, price: float | None = None, qty: int = 1, insured: bool = True, appt: str | None = None) -> dict:
        return {"code": code, "date": day(days_ago), "qty": qty, "unit_price": price or billing.PRICE_LIST[code][1],
                "insurance_applied": insured, "appointment_id": appt}

    # Alice: knee work-up with an X-ray billed twice and the MRI above list price. Left open to check live.
    billing.issue("bill-alice-1", "pat-alice", [line("visit-orthopedics", 20), line("xray-knee", 20), line("xray-knee", 20),
                                                 line("mri-knee", 18, price=1450.0), line("facility-fee", 20)], PPO)
    # Dev: insurance left off the ECG. Open.
    billing.issue("bill-dev-1", "pat-dev", [line("visit-cardiology", 15), line("ecg", 15, insured=False), line("blood-panel", 15)], PPO)
    # Kofi: billed for the cardiology visit he cancelled. He checked it; the dispute waits for billing staff.
    cancelled = next(a for a in repo.list_appointments("pat-kofi") if a["status"] == "cancelled")
    billing.issue("bill-kofi-1", "pat-kofi", [{**line("visit-cardiology", 3, appt=cancelled["id"]), "date": cancelled["start"][:10]}, line("facility-fee", 3)], SELF_PAY)
    billing.request_check("pat-kofi", "bill-kofi-1", "patient:pat-kofi")
    # Beatriz: physio priced above the list; Mora approved her dispute, so the bill is lower.
    billing.issue("bill-beatriz-1", "pat-beatriz", [line("visit-orthopedics", 12), line("visit-physiotherapy", 8, price=165.0, qty=3)], PPO)
    billing.request_check("pat-beatriz", "bill-beatriz-1", "patient:pat-beatriz")
    approvals.decide("review-dispute-bill-beatriz-1", MORA, True)
    # Goran: a self-pay blood panel he disputed; Lee checked and kept the charge.
    billing.issue("bill-goran-1", "pat-goran", [line("visit-general-medicine", 10), line("blood-panel", 10, price=110.0)], SELF_PAY)
    billing.request_check("pat-goran", "bill-goran-1", "patient:pat-goran")
    approvals.decide("review-dispute-bill-goran-1", LEE, False)
    # Correct bills: what most statements look like.
    for pat, code, n in [("bob", "visit-general-medicine", 25), ("carol", "visit-orthopedics", 14), ("emeka", "visit-dermatology", 9),
                         ("hana", "visit-cardiology", 30), ("lena", "visit-physiotherapy", 6), ("tara", "visit-cardiology", 4)]:
        billing.issue(f"bill-{pat}-1", f"pat-{pat}", [line(code, n), line("facility-fee", n)], PPO)


def load() -> dict:
    """Load the demo once. Returns what was created, or {"skipped": True}."""
    try:
        db.create(*MARKER, {"at": clock.iso()})
    except Conflict:
        return {"skipped": True}
    # Run side effects in this process, whatever the deployment's event bus is.
    bus, config.EVENT_BUS = config.EVENT_BUS, "inline"
    now = clock.now()
    try:
        _simulate_recovery(now)
        clock.freeze(None)
        _appointments()
        _supply()
        _bills()
    finally:
        clock.freeze(None)
        config.EVENT_BUS = bus
    return summary()


def summary() -> dict:
    episodes = db.query("episodes")
    return {
        "episodes": {s: sum(e["status"] == s for e in episodes) for s in ("active", "completed", "closed")},
        "checkins": len(db.query("checkins")),
        "reviews_pending": len(db.query("reviews", {"status": "pending"})),
        "reviews_decided": len(db.query("reviews")) - len(db.query("reviews", {"status": "pending"})),
        "purchase_orders": {p["id"]: p["status"] for p in db.query("purchase_orders")},
        "messages": len(db.query("outbox")),
        "audit_entries": len(db.query("audit")),
        "referrals": len(db.query("referrals")),
        "waitlist": len(db.query("waitlist")),
        "bills": {b["id"]: b["status"] for b in db.query("bills")},
    }


if __name__ == "__main__":
    import json

    print(json.dumps(load(), indent=2))
