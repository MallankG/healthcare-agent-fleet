"""Human approval boundary. Agents and workflows can only *request* a review;
only an authenticated human with the required role can decide one."""
from collections.abc import Callable
from datetime import timedelta

from . import audit, clock, events
from .auth import Principal
from .db import db
from .errors import Conflict, NotFound, RuleViolation

_on_decided: dict[str, Callable[[dict], None]] = {}


def on_decided(kind: str):
    """Register the idempotent side effect of a decided review of this kind."""

    def register(fn: Callable[[dict], None]) -> Callable[[dict], None]:
        _on_decided[kind] = fn
        return fn

    return register


def request_review(
    review_id: str,
    kind: str,
    required_role: str,
    payload: dict,
    *,
    requested_by: str,
    patient_id: str | None = None,
    assignees: list[str] | None = None,
    approvals_needed: int = 1,
    due_in: timedelta = timedelta(hours=4),
) -> dict:
    doc = {
        "kind": kind,
        "required_role": required_role,
        "payload": payload,
        "requested_by": requested_by,
        "patient_id": patient_id,
        "assignees": assignees or [],  # empty => anyone with the role
        "approvals_needed": approvals_needed,
        "decisions": [],
        "status": "pending",
        "applied": False,
        "created_at": clock.iso(),
        "due_at": (clock.now() + due_in).isoformat(),
        "reminders": 0,
    }
    try:
        review = db.create("reviews", review_id, doc)
    except Conflict:
        return db.get("reviews", review_id)  # same request delivered twice
    audit.record(requested_by, "review.request", f"reviews/{review_id}")
    return review


def _visible(review: dict, p: Principal) -> bool:
    return review["required_role"] == p.role and (not review["assignees"] or p.sub in review["assignees"])


def pending_for(p: Principal) -> list[dict]:
    reviews = db.query("reviews", {"status": "pending", "required_role": p.role})
    audit.record(p.actor, "review.list", "reviews")
    return sorted((r for r in reviews if _visible(r, p)), key=lambda r: r["created_at"])


def decide(review_id: str, p: Principal, approve: bool) -> dict:
    def apply(r: dict) -> dict:
        if not _visible(r, p):
            raise NotFound(review_id)
        if r["status"] != "pending":
            raise Conflict("already decided")
        if approve and r["requested_by"] == p.actor:
            raise RuleViolation("you cannot approve your own request")
        if any(d["by"] == p.sub for d in r["decisions"]):
            raise Conflict("you have already decided this review")
        r["decisions"].append({"by": p.sub, "approve": approve, "at": clock.iso()})
        if not approve:
            r["status"] = "rejected"
        elif sum(d["approve"] for d in r["decisions"]) >= r["approvals_needed"]:
            r["status"] = "approved"
        return r

    try:
        review = db.update("reviews", review_id, apply)
    except KeyError:
        raise NotFound(review_id)
    audit.record(p.actor, "review.approve" if approve else "review.reject", f"reviews/{review_id}")
    if review["status"] != "pending":
        events.publish("review.decided", key=f"decided-{review_id}", review_id=review_id)
    return review


@events.on("review.decided")
def _apply_decision(key: str, review_id: str) -> None:
    review = db.get("reviews", review_id)
    if review is None or review["applied"] or review["status"] == "pending":
        return
    effect = _on_decided.get(review["kind"])
    if effect:
        effect(review)  # must be idempotent
    db.update("reviews", review_id, lambda r: {**r, "applied": True})


def reconcile() -> int:
    """Re-publish decisions whose side effect never ran (crash between the
    decision and the event). Called from the scheduler tick."""
    stuck = [
        r
        for status in ("approved", "rejected")
        for r in db.query("reviews", {"status": status, "applied": False})
    ]
    for r in stuck:
        events.publish("review.decided", key=f"decided-{r['id']}", review_id=r["id"])
    return len(stuck)
