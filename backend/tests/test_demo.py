"""The demo data tells the story every screen needs, through the real API."""
from app import clock, demo
from app.db import db
from conftest import ALICE, KIM, LEE, auth

HANA, NAIR, OSEI = auth("pat-hana", "patient"), auth("prac-nair", "clinician"), auth("prac-osei", "clinician")


def test_demo_story_through_the_api(client):
    clock.freeze(None)  # the demo uses the real clock for future slots
    try:
        seeded = demo.load()
        assert demo.load() == {"skipped": True}  # second load is a no-op
        assert {k: seeded["bills"][k] for k in ("bill-alice-1", "bill-kofi-1", "bill-beatriz-1", "bill-goran-1")} == {
            "bill-alice-1": "open", "bill-kofi-1": "disputed", "bill-beatriz-1": "adjusted", "bill-goran-1": "upheld"}
        assert seeded["episodes"] == {"active": 8, "completed": 2, "closed": 0}
        assert seeded["purchase_orders"] == {"po-gloves-m-1": "received", "po-iv-set-1": "draft",
                                             "po-gauze-4x4-1": "rejected", "po-masks-n95-1": "draft",
                                             "po-suture-kit-1": "received", "po-sanitizer-500ml-1": "transmitted"}

        # Patient: two upcoming appointments, a recovery plan with full adherence, messages.
        appts = [a for a in client.get("/appointments", headers=ALICE).json() if a["status"] == "booked"]
        assert {a["service"] for a in appts} == {"cardiology", "orthopedics"}
        [ep] = client.get("/recovery", headers=ALICE).json()["episodes"]
        assert ep["adherence"]["missed"] == 0 and ep["adherence"]["answered"] >= 4
        assert len(client.get("/messages", headers=ALICE).json()) >= 5

        # Waitlist: Hana was told a cardiology slot opened.
        assert any("has opened" in m["body"] for m in client.get("/messages", headers=HANA).json())

        # Clinicians: escalations waiting with the right doctors; Osei's was already acknowledged.
        kim = client.get("/reviews", headers=KIM).json()
        assert [r["patient_id"] for r in kim] == ["pat-dev"]
        assert [r["payload"]["reasons"] for r in client.get("/reviews", headers=NAIR).json()] == [["missed check-ins"]]
        assert client.get("/reviews", headers=OSEI).json() == []
        kims = {p["patient_id"]: p for p in client.get("/clinician/patients", headers=KIM).json()}
        assert kims["pat-dev"]["episodes"][0]["adherence"]["escalations"] == 1

        # Ops: two orders waiting (IV sets already has one of two approvals), stock reflects the received gloves.
        ops = client.get("/reviews", headers=LEE).json()
        assert [r["payload"]["bill_id"] for r in ops if r["kind"] == "bill_dispute"] == ["bill-kofi-1"]
        ops = [r for r in ops if r["kind"] == "purchase_order"]
        assert {r["payload"]["item"] for r in ops} == {"iv-set", "masks-n95"}
        assert next(r for r in ops if r["payload"]["item"] == "iv-set")["decisions"][0]["by"] == "ops-mora"
        stock = {s["id"]: s for s in client.get("/supply", headers=LEE).json()["stock"]}
        assert stock["gloves-m"]["on_hand"] == 540
        assert len(client.get("/audit?limit=500", headers=LEE).json()) >= 60
    finally:
        db.delete(*demo.MARKER)
