"""Token-bucket rate limiting.

Each key (a user, a client address) has a bucket that holds up to `per_minute`
tokens and refills continuously. A request spends one token; an empty bucket
means 429 with a Retry-After header. Unlike a fixed window, a client cannot
double its rate by straddling a window boundary.

ponytail: buckets live in this process, so with N instances a client can get
up to N times the limit. That is acceptable with Cloud Run capped at a few
instances; the hard limit at scale belongs at the edge (the Cloud Armor rule
in infra/terraform/edge.tf) or in a shared store.
"""
import math
import threading
import time

from fastapi import HTTPException

_now = time.monotonic
_buckets: dict[str, tuple[float, float]] = {}  # key -> (tokens, last refill time)
_lock = threading.Lock()
MAX_KEYS = 50_000


def wait_seconds(key: str, per_minute: int, burst: int | None = None) -> float:
    """Spend a token for `key`. Returns 0 if allowed, else seconds until one is available.
    `burst` caps the bucket (default: a full minute's worth)."""
    cap = float(burst or per_minute)
    now = _now()
    with _lock:
        if len(_buckets) > MAX_KEYS:
            _buckets.clear()  # bounded memory; everyone gets a fresh bucket
        tokens, last = _buckets.get(key, (cap, now))
        tokens = min(cap, tokens + (now - last) * per_minute / 60)
        if tokens >= 1:
            _buckets[key] = (tokens - 1, now)
            return 0.0
        _buckets[key] = (tokens, now)
        return (1 - tokens) * 60 / per_minute


def retry_after(seconds: float) -> dict:
    return {"Retry-After": str(max(1, math.ceil(seconds)))}


def check(key: str, per_minute: int) -> None:
    wait = wait_seconds(key, per_minute)
    if wait:
        raise HTTPException(429, "rate limit exceeded", headers=retry_after(wait))


def exhausted(key: str, per_minute: int) -> float:
    """Like wait_seconds but without spending: is this key currently out of tokens?"""
    now = _now()
    with _lock:
        tokens, last = _buckets.get(key, (float(per_minute), now))
        tokens = min(float(per_minute), tokens + (now - last) * per_minute / 60)
    return 0.0 if tokens >= 1 else (1 - tokens) * 60 / per_minute


_days: dict[str, tuple[str, int]] = {}  # key -> (UTC date, count)


def daily(key: str, per_day: int) -> bool:
    """Spend one of today's `per_day` allowance for `key`. False once it is used up."""
    today = time.strftime("%Y-%m-%d", time.gmtime())
    with _lock:
        day, used = _days.get(key, (today, 0))
        if day != today:
            used = 0
        if used >= per_day:
            return False
        _days[key] = (today, used + 1)
        return True


def reset() -> None:
    with _lock:
        _buckets.clear()
        _days.clear()
