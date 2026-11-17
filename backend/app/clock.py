"""The only source of 'now', so tests can run a multi-day workflow instantly."""
from datetime import datetime, timezone

_fixed: datetime | None = None


def now() -> datetime:
    return _fixed or datetime.now(timezone.utc)


def iso() -> str:
    return now().isoformat()


def freeze(at: datetime | None) -> None:
    global _fixed
    _fixed = at


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
