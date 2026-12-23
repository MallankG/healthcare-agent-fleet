"""Billing: the agent finds errors and drafts a dispute; only a human changes what is owed."""
from app import billing
from app.db import db
from conftest import ALICE, BOB, KIM, LEE, MORA

PPO = {"name": "Test PPO", "covers": 0.8}


def line(code, date="2027-01-02", price=None, qty=1, insured=True, appt=None):
    return {"code": code, "date": date, "qty": qty, "unit_price": price or billing.PRICE_LIST[code][1],
            "insurance_applied": insured, "appointment_id": appt}


def bill(lines, insurance=PPO, bill_id="bill-1", patient="pat-alice"):
    return billing.issue(bill_id, patient, lines, insurance)


def test_each_rule_and_its_saving(client):
    slot = client.get("/slots?service=cardiology", headers=ALICE).json()[0]["id"]
    appt = client.post("/appointments", json={"slot_id": slot}, headers=ALICE).json()
    client.delete(f"/appointments/{appt['id']}", headers=ALICE)
    b = bill([
        line("visit-cardiology", appt=appt["id"]),        # cancelled visit: patient share 44
        line("xray-knee"), line("xray-knee"),             # duplicate: 32
        line("mri-knee", price=1300.0),                   # over list by 100, insured: 20
        line("ecg", insured=False),                       # insurance left off: 95 * 0.8 = 76
        line("blood-panel"),                              # correct
    ])
    found = {f["line_id"]: (f["reason"].split()[0], f["saving"]) for f in billing.audit_bill(b)}
    assert found == {"l1": ("Charged", 44.0), "l3": ("Same", 32.0), "l4": ("Priced", 20.0), "l5": ("Insurance", 76.0)}


def test_a_correct_bill_has_no_findings_and_stays_open(client):
    bill([line("visit-cardiology"), line("facility-fee")])
    r = client.post("/bills/bill-1/check", headers=ALICE).json()
    assert r["findings"] == [] and r["bill"]["status"] == "open"
    assert client.get("/reviews", headers=LEE).json() == []


def test_check_drafts_a_dispute_but_does_not_change_the_bill(client):
    bill([line("xray-knee"), line("xray-knee")])
    r = client.post("/bills/bill-1/check", headers=ALICE).json()
    assert r["saving"] == 32.0 and r["bill"]["status"] == "disputed" and r["bill"]["totals"]["due"] == 64.0
    [review] = client.get("/reviews", headers=LEE).json()
    assert review["kind"] == "bill_dispute" and "billed twice" in review["payload"]["letter"]
    assert client.get("/reviews", headers=KIM).json() == []  # clinicians do not see billing
    assert client.post("/bills/bill-1/check", headers=ALICE).status_code == 409  # one dispute per bill


def test_approval_reduces_the_bill_and_tells_the_patient(client):
    bill([line("xray-knee"), line("xray-knee")])
    client.post("/bills/bill-1/check", headers=ALICE)
    assert client.post("/reviews/review-dispute-bill-1/decision", json={"approve": True}, headers=MORA).status_code == 200
    [b] = client.get("/bills", headers=ALICE).json()
    assert b["status"] == "adjusted" and b["totals"]["due"] == 32.0 and b["totals"]["adjustments"] == 32.0
    assert any("reduced by $32.00" in m["body"] for m in client.get("/messages", headers=ALICE).json())


def test_rejection_keeps_the_charges(client):
    bill([line("xray-knee"), line("xray-knee")])
    client.post("/bills/bill-1/check", headers=ALICE)
    client.post("/reviews/review-dispute-bill-1/decision", json={"approve": False}, headers=LEE)
    [b] = client.get("/bills", headers=ALICE).json()
    assert b["status"] == "upheld" and b["totals"]["due"] == 64.0


def test_patients_only_see_and_check_their_own_bills(client):
    bill([line("xray-knee"), line("xray-knee")])
    assert client.get("/bills", headers=BOB).json() == []
    assert client.post("/bills/bill-1/check", headers=BOB).status_code == 404
    assert client.get("/bills", headers=LEE).status_code == 403
    assert db.get("bills", "bill-1")["status"] == "open"


def test_issuing_twice_keeps_the_first_bill(client):
    bill([line("ecg")])
    assert bill([line("mri-knee")])["lines"][0]["code"] == "ecg"


def test_a_line_with_two_errors_gets_both_savings(client):
    b = bill([line("mri-knee", price=1450.0, insured=False)])  # owes 1450; should owe 1200 * 0.2 = 240
    [f] = billing.audit_bill(b)
    assert f["saving"] == 1210.0 and "list price" in f["reason"] and "insurance" in f["reason"]


def test_a_decision_still_applies_if_the_bill_was_never_marked_disputed(client):
    bill([line("xray-knee"), line("xray-knee")])
    client.post("/bills/bill-1/check", headers=ALICE)
    db.update("bills", "bill-1", lambda b: {**b, "status": "open"})  # crash between review and bill update
    client.post("/reviews/review-dispute-bill-1/decision", json={"approve": True}, headers=MORA)
    assert db.get("bills", "bill-1")["status"] == "adjusted"
