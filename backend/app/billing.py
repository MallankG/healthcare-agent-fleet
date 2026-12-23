"""Hospital bills. A billing agent checks a patient's bill against the hospital's
own price list and the appointment record, and drafts a dispute for anything
that looks wrong. Nothing changes what a patient owes until a human with the
`ops` role approves the dispute.

ponytail: the checks are fixed rules (duplicates, prices above the list,
cancelled visits, insurance left off). Add a model-backed reviewer as another
capability when the rules stop catching real errors; the approval step stays.
"""
from . import approvals, audit, clock, outreach
from .capabilities import capability, dispatch
from .db import db
from .fhir import repo
from .errors import Conflict, NotFound

RULES_VERSION = "billing-rules-1"

# The hospital's own price list (synthetic): code -> (description, price).
PRICE_LIST = {
    "visit-cardiology": ("Cardiology visit", 220.0),
    "visit-orthopedics": ("Orthopedics visit", 240.0),
    "visit-physiotherapy": ("Physiotherapy session", 120.0),
    "visit-general-medicine": ("General medicine visit", 150.0),
    "visit-dermatology": ("Dermatology visit", 180.0),
    "ecg": ("Electrocardiogram (ECG)", 95.0),
    "xray-knee": ("Knee X-ray", 160.0),
    "mri-knee": ("Knee MRI", 1200.0),
    "blood-panel": ("Blood panel", 85.0),
    "facility-fee": ("Facility fee", 75.0),
}


def _share(line: dict, covers: float) -> float:
    """What the patient owes for one line, after insurance."""
    amount = line["unit_price"] * line["qty"]
    return amount * (1 - covers) if line["insurance_applied"] else amount


def totals(bill: dict) -> dict:
    covers = bill["insurance"]["covers"]
    charged = sum(l["unit_price"] * l["qty"] for l in bill["lines"])
    patient_share = sum(_share(l, covers) for l in bill["lines"])
    adjusted = sum(a["saving"] for a in bill["adjustments"])
    return {
        "charged": round(charged, 2),
        "insurance_paid": round(charged - patient_share, 2),
        "adjustments": round(adjusted, 2),
        "due": round(max(0.0, patient_share - adjusted), 2),
    }


def _view(bill: dict) -> dict:
    return {**bill, "totals": totals(bill)}


def issue(bill_id: str, patient_id: str, lines: list[dict], insurance: dict) -> dict:
    """Create a bill once. `lines`: code, date, qty, unit_price, insurance_applied, optional appointment_id."""
    doc = {
        "patient_id": patient_id,
        "issued_at": clock.iso(),
        "insurance": insurance,
        "lines": [
            {"id": f"l{i + 1}", "description": PRICE_LIST[l["code"]][0], "appointment_id": None, **l}
            for i, l in enumerate(lines)
        ],
        "adjustments": [],
        "status": "open",
    }
    try:
        return db.create("bills", bill_id, doc)
    except Conflict:
        return db.get("bills", bill_id)


def list_bills(patient_id: str, actor: str) -> list[dict]:
    audit.record(actor, "bill.list", f"patients/{patient_id}/bills")
    return [_view(b) for b in sorted(db.query("bills", {"patient_id": patient_id}), key=lambda b: b["issued_at"], reverse=True)]


def _owned(patient_id: str, bill_id: str) -> dict:
    bill = db.get("bills", bill_id)
    if bill is None or bill["patient_id"] != patient_id:
        raise NotFound(bill_id)
    return bill


@capability("billing.audit_bill", agent="billing")
def audit_bill(bill: dict) -> list[dict]:
    """One finding per line, with every reason that applies to it."""
    covers = bill["insurance"]["covers"]
    seen: set[tuple[str, str]] = set()
    findings = []
    for line in bill["lines"]:
        share = _share(line, covers)
        appt = repo.get_appointment(line["appointment_id"]) if line["appointment_id"] else None
        # What the patient should owe: the list price, with insurance applied whenever the plan covers it.
        fair = PRICE_LIST[line["code"]][1] * line["qty"] * (1 - covers)
        key = (line["code"], line["date"])
        if appt and appt["status"] == "cancelled":
            reasons, saving = ["Charged for a visit that was cancelled"], share
        elif key in seen:
            reasons, saving = ["Same charge billed twice on the same day"], share
        else:
            seen.add(key)
            reasons = []
            if line["unit_price"] > PRICE_LIST[line["code"]][1]:
                reasons.append(f"Priced above the hospital's list price of ${PRICE_LIST[line['code']][1]:,.2f}")
            if not line["insurance_applied"] and covers > 0:
                reasons.append(f"Insurance ({bill['insurance']['name']}) was not applied")
            saving = share - fair
            if not reasons or saving < 0.01:
                continue
        seen.add(key)
        reason = "; ".join(reasons[:1] + [r[0].lower() + r[1:] for r in reasons[1:]])
        findings.append({"line_id": line["id"], "description": line["description"], "date": line["date"], "reason": reason, "saving": round(saving, 2)})
    return findings


def letter(bill_id: str, findings: list[dict]) -> str:
    items = "\n".join(f"- {f['date']} {f['description']}: {f['reason']} (${f['saving']:,.2f})" for f in findings)
    total = sum(f["saving"] for f in findings)
    return (
        f"Re: bill {bill_id}\n\nI am asking you to review these charges, which appear to be billed in error:\n"
        f"{items}\n\nTogether these come to ${total:,.2f}. Please correct the bill and send me an updated statement."
    )


def request_check(patient_id: str, bill_id: str, actor: str) -> dict:
    """The patient asks the billing agent to check a bill. Findings become a
    dispute that billing staff decide; the bill itself is not changed here."""
    bill = _owned(patient_id, bill_id)
    if bill["status"] != "open":
        raise Conflict("this bill already has a dispute" if bill["status"] == "disputed" else "this bill has already been reviewed")
    findings = dispatch("billing.audit_bill", bill=bill)
    audit.record(actor, "bill.check", f"bills/{bill_id}", version=RULES_VERSION)
    if not findings:
        return {"findings": [], "saving": 0.0, "bill": _view(bill)}
    saving = round(sum(f["saving"] for f in findings), 2)
    review = approvals.request_review(
        f"review-dispute-{bill_id}",
        "bill_dispute",
        "ops",
        {"bill_id": bill_id, "findings": findings, "saving": saving, "due": totals(bill)["due"], "letter": letter(bill_id, findings)},
        requested_by=actor,
        patient_id=patient_id,
    )
    bill = db.update("bills", bill_id, lambda b: {**b, "status": "disputed", "review_id": review["id"]} if b["status"] == "open" else b)
    outreach.send(
        f"dispute-opened-{bill_id}",
        patient_id,
        f"We found {len(findings)} possible billing error(s) worth ${saving:,.2f} and sent a dispute to billing staff. "
        "Your bill is on hold until they decide.",
    )
    return {"findings": findings, "saving": saving, "bill": _view(bill)}


@approvals.on_decided("bill_dispute")
def _dispute_decided(review: dict) -> None:
    p = review["payload"]
    bill_id = p["bill_id"]
    if review["status"] == "approved":
        adjustments = [{"line_id": f["line_id"], "reason": f["reason"], "saving": f["saving"], "at": clock.iso()} for f in p["findings"]]
        db.update("bills", bill_id, lambda b: {**b, "status": "adjusted", "adjustments": adjustments} if b["status"] in ("open", "disputed") else b)
        body = f"Billing staff approved your dispute. Your bill was reduced by ${p['saving']:,.2f}."
    else:
        db.update("bills", bill_id, lambda b: {**b, "status": "upheld"} if b["status"] in ("open", "disputed") else b)
        body = "Billing staff checked your dispute and kept the charges as billed. Reply in your inbox if you have questions."
    outreach.send(f"dispute-decided-{bill_id}", review["patient_id"], body)

