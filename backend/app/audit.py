"""Append-only record of who read or changed what. Entries carry identifiers
and action names only: never message text or clinical values."""
import json
import logging
import uuid

from . import clock
from .db import db

log = logging.getLogger("audit")


def record(actor: str, action: str, resource: str, ok: bool = True, version: str | None = None) -> None:
    """`version` identifies the model+prompt or rule set behind an automated action."""
    entry = {"at": clock.iso(), "actor": actor, "action": action, "resource": resource, "ok": ok, "version": version}
    db.create("audit", uuid.uuid4().hex, entry)
    log.info(json.dumps({"audit": entry}))
