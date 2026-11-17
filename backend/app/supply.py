"""Supply replenishment. Agents (deterministic capability handlers today) check
stock, get a quote and draft a purchase order. Nothing is sent to a supplier
until humans with the `ops` role authorise it."""
from . import approvals, audit, clock, events, supplier
from .capabilities import capability, dispatch
from .db import db
from .errors import Conflict, NotFound, RuleViolation

SECOND_APPROVER_OVER = 5000.0  # order total that needs two approvers


@capability("inventory.check_stock", agent="inventory")
def check_stock(item: str) -> dict:
    s = db.get("stock", item)
    if s is None:
        raise NotFound(item)
    return {**s, "needs_reorder": s["on_hand"] + s["on_order"] < s["reorder_point"]}


@capability("procurement.request_quote", agent="procurement")
def request_quote(item: str, quantity: int) -> dict:
    q = supplier.quote(item, quantity)
    price = q.get("unit_price")
    if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
        raise RuleViolation("supplier returned an unusable price")
    return {"unit_price": float(price), "lead_days": int(q.get("lead_days", 0)), "note": str(q.get("note", ""))[:500]}


@capability("procurement.draft_po", agent="procurement")
def draft_po(po_id: str, item: str, quantity: int, quote: dict, max_unit_price: float) -> dict:
    flags = ["unit price above our limit"] if quote["unit_price"] > max_unit_price else []
    po = {
        "item": item,
        "quantity": quantity,
        "unit_price": quote["unit_price"],
        "total": round(quote["unit_price"] * quantity, 2),
        "lead_days": quote["lead_days"],
        "supplier_note": quote["note"],  # untrusted text: displayed, never acted on
        "flags": flags,
        "status": "draft",
        "created_at": clock.iso(),
    }
    try:
        return db.create("purchase_orders", po_id, po)
    except Conflict:
        return db.get("purchase_orders", po_id)


def replenish(item: str, requested_by: str) -> dict:
    level = dispatch("inventory.check_stock", item=item)
    if not level["needs_reorder"]:
        return {"needs_reorder": False, "case": None}

    # One open case per item: the case document's ID is the item.
    try:
        case = db.create("supply_cases", item, {"item": item, "seq": 1, "status": "open", "opened_at": clock.iso()})
    except Conflict:
        def reopen(c: dict) -> dict:
            if c["status"] == "open":
                raise Conflict("open")
            return {**c, "seq": c["seq"] + 1, "status": "open", "opened_at": clock.iso()}

        try:
            case = db.update("supply_cases", item, reopen)
        except Conflict:
            case = db.get("supply_cases", item)
            if case.get("review_id"):
                return {"needs_reorder": True, "case": case}
            # else: a previous run died before drafting; finish it (all IDs are deterministic)

    po_id = f"po-{item}-{case['seq']}"
    # Quantity always comes from our own reorder rule, never from the supplier.
    quantity = level["reorder_qty"]
    quote = dispatch("procurement.request_quote", item=item, quantity=quantity)
    po = dispatch("procurement.draft_po", po_id=po_id, item=item, quantity=quantity, quote=quote, max_unit_price=level["max_unit_price"])
    review = approvals.request_review(
        f"review-{po_id}",
        "purchase_order",
        "ops",
        {"po_id": po_id, "item": item, "quantity": quantity, "total": po["total"], "flags": po["flags"], "on_hand": level["on_hand"]},
        requested_by=requested_by,
        approvals_needed=2 if po["total"] > SECOND_APPROVER_OVER else 1,
    )
    case = db.update("supply_cases", item, lambda c: {**c, "po_id": po_id, "review_id": review["id"]})
    audit.record(requested_by, "supply.case_open", f"supply_cases/{item}")
    return {"needs_reorder": True, "case": case}


@approvals.on_decided("purchase_order")
def _po_decided(review: dict) -> None:
    po_id = review["payload"]["po_id"]
    if review["status"] == "approved":
        db.update("purchase_orders", po_id, lambda p: {**p, "status": "authorized"} if p["status"] == "draft" else p)
        events.publish("po.transmit", key=f"transmit-{po_id}", po_id=po_id)
    else:
        po = db.update("purchase_orders", po_id, lambda p: {**p, "status": "rejected"} if p["status"] == "draft" else p)
        db.update("supply_cases", po["item"], lambda c: {**c, "status": "closed"})


@events.on("po.transmit")
def _transmit(key: str, po_id: str) -> None:
    po = db.get("purchase_orders", po_id)
    if po is None or po["status"] != "authorized":
        return  # never authorised, or already transmitted
    confirmation = supplier.place_order(po_id, po["item"], po["quantity"])["confirmation"]

    def mark(p: dict) -> dict:
        return {**p, "status": "transmitted", "confirmation": confirmation} if p["status"] == "authorized" else p

    if db.update("purchase_orders", po_id, mark)["confirmation"] == confirmation:
        # on_order is added once: guarded by a marker document for this PO.
        try:
            db.create("stock_moves", f"ordered-{po_id}", {"po_id": po_id})
        except Conflict:
            return
        db.update("stock", po["item"], lambda s: {**s, "on_order": s["on_order"] + po["quantity"]})
        audit.record("system", "supply.po_transmit", f"purchase_orders/{po_id}")


def receive(po_id: str, actor: str) -> dict:
    po = db.get("purchase_orders", po_id)
    if po is None:
        raise NotFound(po_id)
    if po["status"] != "transmitted":
        raise Conflict("only a transmitted order can be received")
    try:
        db.create("stock_moves", f"received-{po_id}", {"po_id": po_id})
    except Conflict:
        raise Conflict("already received")
    qty = po["quantity"]
    db.update("stock", po["item"], lambda s: {**s, "on_hand": s["on_hand"] + qty, "on_order": max(0, s["on_order"] - qty)})
    db.update("supply_cases", po["item"], lambda c: {**c, "status": "closed"})
    audit.record(actor, "supply.receive", f"purchase_orders/{po_id}")
    return db.update("purchase_orders", po_id, lambda p: {**p, "status": "received"})


def scheduled_check() -> int:
    opened = 0
    for s in db.query("stock"):
        result = replenish(s["id"], requested_by="system")
        opened += bool(result["needs_reorder"])
    return opened


def overview() -> dict:
    return {
        "stock": sorted(db.query("stock"), key=lambda s: s["id"]),
        "cases": db.query("supply_cases"),
        "purchase_orders": sorted(db.query("purchase_orders"), key=lambda p: p["created_at"], reverse=True),
    }
