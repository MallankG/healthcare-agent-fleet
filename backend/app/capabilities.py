"""Capability registry. Workflows ask for a capability by name
("risk.evaluate"), not for a specific agent, so agents can be added, swapped
or switched off without touching the workflows that use them."""
from collections.abc import Callable

from .db import db
from .errors import RuleViolation

_registry: dict[str, dict] = {}


def capability(name: str, *, agent: str):
    def register(fn: Callable[..., dict]) -> Callable[..., dict]:
        if name in _registry:
            raise ValueError(f"capability {name!r} already registered")
        _registry[name] = {"name": name, "agent": agent, "fn": fn}
        return fn

    return register


def enabled(name: str) -> bool:
    flag = db.get("flags", name)
    return flag is None or flag["enabled"]


def set_enabled(name: str, value: bool) -> None:
    db.set("flags", name, {"enabled": value})


def dispatch(name: str, **payload) -> dict:
    if name not in _registry:
        raise LookupError(f"no agent provides capability {name!r}")
    entry = _registry[name]
    if not (enabled(name) and enabled(f"agent:{entry['agent']}")):
        raise RuleViolation(f"capability {name!r} is switched off")
    return entry["fn"](**payload)


def fleet() -> list[dict]:
    agents: dict[str, dict] = {}
    for entry in _registry.values():
        a = agents.setdefault(
            entry["agent"], {"agent": entry["agent"], "enabled": enabled(f"agent:{entry['agent']}"), "capabilities": []}
        )
        a["capabilities"].append({"name": entry["name"], "enabled": enabled(entry["name"])})
    return sorted(agents.values(), key=lambda a: a["agent"])
