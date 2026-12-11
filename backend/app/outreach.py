"""Messages to patients and staff. Everything goes through `send`, which is the
one place that guarantees the emergency guidance is attached.

ponytail: the only channel is the in-app inbox (the `outbox` collection, read
by the portals). SMS/email/voice need a provider account and consent rules;
add them as deliverers that read queued `outbox` documents.
"""
from . import clock
from .db import db
from .errors import Conflict

EMERGENCY = (
    "If you have severe or worsening symptoms, call your local emergency number now. "
    "This service is not monitored for emergencies."
)


def send(key: str, to: str, body: str, *, patient_facing: bool = True) -> bool:
    """Queue a message once per key. Returns False if this key was already sent."""
    text = f"{body}\n\n{EMERGENCY}" if patient_facing else body
    try:
        db.create("outbox", key, {"to": to, "body": text, "at": clock.iso(), "channel": "inbox"})
        return True
    except Conflict:
        return False


def inbox(recipient: str) -> list[dict]:
    return sorted(db.query("outbox", {"to": recipient}), key=lambda m: m["at"], reverse=True)
