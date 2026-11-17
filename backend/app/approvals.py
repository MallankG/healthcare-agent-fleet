"""Human approval boundary. Agents and workflows can only *request* a review;
only an authenticated human with the required role can decide one."""
from . import store
from .auth import Principal


class NotAllowed(Exception):
    pass


def request_review(kind: str, required_role: str, payload: dict) -> dict:
    review = {
        "id": store.new_id("review"),
        "kind": kind,
        "required_role": required_role,
        "payload": payload,
        "status": "pending",
        "decided_by": None,
    }
    store.reviews[review["id"]] = review
    return review


def pending_for(role: str) -> list[dict]:
    return [
        r for r in store.reviews.values() if r["required_role"] == role and r["status"] == "pending"
    ]


def decide(review_id: str, principal: Principal, approve: bool) -> dict:
    review = store.reviews.get(review_id)
    if review is None or review["required_role"] != principal.role:
        raise NotAllowed(review_id)
    if review["status"] != "pending":
        raise NotAllowed("already decided")
    review["status"] = "approved" if approve else "rejected"
    review["decided_by"] = principal.sub
    if review["kind"] == "purchase_order":
        po = store.purchase_orders[review["payload"]["po_id"]]
        po["status"] = "authorized" if approve else "rejected"
    return review
