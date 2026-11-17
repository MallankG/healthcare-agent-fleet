"""Synthetic in-memory data.

ponytail: process-local dicts, lost on restart, single instance only.
Replace with the FHIR R4 store (slots, appointments) and Firestore
(reviews, purchase orders, recovery episodes) in milestone M1.
"""
import itertools

slots: dict[str, dict] = {}
appointments: dict[str, dict] = {}
reviews: dict[str, dict] = {}
purchase_orders: dict[str, dict] = {}
stock: dict[str, dict] = {}
_ids = itertools.count(1)


def new_id(prefix: str) -> str:
    return f"{prefix}-{next(_ids)}"


def reset() -> None:
    for table in (slots, appointments, reviews, purchase_orders, stock):
        table.clear()
    for i, (service, location, start) in enumerate(
        [
            ("cardiology", "Main Clinic", "2027-01-11T14:00:00Z"),
            ("cardiology", "Main Clinic", "2027-01-11T15:00:00Z"),
            ("physiotherapy", "North Campus", "2027-01-12T09:00:00Z"),
        ],
        start=1,
    ):
        slots[f"slot-{i}"] = {
            "id": f"slot-{i}",
            "service": service,
            "location": location,
            "start": start,
            "status": "free",
        }
    stock["gloves-m"] = {"item": "gloves-m", "on_hand": 40, "reorder_point": 100, "reorder_qty": 500}
    stock["saline-1l"] = {"item": "saline-1l", "on_hand": 300, "reorder_point": 100, "reorder_qty": 200}


reset()
