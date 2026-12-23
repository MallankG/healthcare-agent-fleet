"""Synthetic supplier. Stands in for a real supplier API.

Anything a supplier returns is untrusted data. `note` is free text and is only
ever stored and shown; prices are checked against our own limits.
"""

CATALOG = {"gloves-m": 0.12, "saline-1l": 2.40, "syringe-5ml": 0.35, "iv-set": 14.00, "masks-n95": 0.95,
           "gauze-4x4": 0.11, "alcohol-swab": 0.02, "wound-dressing": 2.10,
           "suture-kit": 3.40, "blood-tube": 0.18, "bandage-roll": 0.60, "sanitizer-500ml": 2.90, "catheter-14fr": 1.80,
           "thermometer-cover": 0.015}
orders: dict[str, dict] = {}  # keyed by idempotency key
quote_note = "Standard terms apply."  # tests overwrite this with hostile text


def quote(item: str, quantity: int) -> dict:
    return {"unit_price": CATALOG[item], "lead_days": 3, "note": quote_note}


def place_order(idempotency_key: str, item: str, quantity: int) -> dict:
    # A real supplier API must honour the idempotency key the same way: this
    # is what makes an at-least-once transmit effectively exactly-once.
    return orders.setdefault(idempotency_key, {"confirmation": f"CONF-{len(orders) + 1}", "item": item, "quantity": quantity})
