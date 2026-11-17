"""Capability registry. Workflows ask for a capability by name
("risk.evaluate"), not for a specific agent, so agents can be added or
swapped without touching the workflows that use them."""
from collections.abc import Callable

_registry: dict[str, Callable[..., dict]] = {}


def capability(name: str):
    def register(fn: Callable[..., dict]) -> Callable[..., dict]:
        if name in _registry:
            raise ValueError(f"capability {name!r} already registered")
        _registry[name] = fn
        return fn

    return register


def dispatch(name: str, **payload) -> dict:
    if name not in _registry:
        raise LookupError(f"no agent provides capability {name!r}")
    return _registry[name](**payload)


def registered() -> list[str]:
    return sorted(_registry)
