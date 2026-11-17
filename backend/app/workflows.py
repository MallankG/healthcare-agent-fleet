"""Recovery and supply workflows, composed from capabilities.

ponytail: these run inline in the request. Real recovery episodes last days:
move each step behind Pub/Sub + Cloud Scheduler with state in Firestore (M2).
"""
from . import approvals, store
from .capabilities import capability, dispatch


@capability("risk.evaluate")
def evaluate_risk(pain: int, fever: bool) -> dict:
    # Fixed, reviewable thresholds, not a model judgement. Clinical owners
    # must set these before any real use.
    escalate = pain >= 8 or fever
    return {"escalate": escalate, "reason": "pain>=8 or fever" if escalate else None}


@capability("inventory.check_stock")
def check_stock(item: str) -> dict:
    s = store.stock[item]
    return {**s, "needs_reorder": s["on_hand"] < s["reorder_point"]}


@capability("procurement.draft_po")
def draft_po(item: str, quantity: int) -> dict:
    po = {"id": store.new_id("po"), "item": item, "quantity": quantity, "status": "draft"}
    store.purchase_orders[po["id"]] = po
    return po


def recovery_checkin(patient_id: str, pain: int, fever: bool) -> dict:
    risk = dispatch("risk.evaluate", pain=pain, fever=fever)
    review = None
    if risk["escalate"]:
        review = approvals.request_review(
            "recovery_escalation",
            "clinician",
            {"patient_id": patient_id, "pain": pain, "fever": fever, "reason": risk["reason"]},
        )
    return {"escalated": risk["escalate"], "review_id": review and review["id"]}


def replenish(item: str) -> dict:
    level = dispatch("inventory.check_stock", item=item)
    if not level["needs_reorder"]:
        return {"needs_reorder": False, "po": None, "review_id": None}
    po = dispatch("procurement.draft_po", item=item, quantity=level["reorder_qty"])
    review = approvals.request_review("purchase_order", "ops", {"po_id": po["id"]})
    return {"needs_reorder": True, "po": po, "review_id": review["id"]}
