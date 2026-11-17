"""Event bus for work that outlives a request.

Handlers must be idempotent: Pub/Sub delivers at least once. The convention is
that every side effect writes a document whose ID is derived from the event
`key`, using `db.create`, so a redelivery finds it and does nothing.
"""
import base64
import json
import logging
from collections import deque
from collections.abc import Callable

from . import config, trace

log = logging.getLogger("events")
_handlers: dict[str, Callable[..., None]] = {}
# ponytail: the inline bus is single-process and unlocked: tests and local
# development only. Production uses Pub/Sub (EVENT_BUS=pubsub).
_queue: deque[dict] = deque()
_draining = False
_publisher = None


def on(event_type: str):
    def register(fn: Callable[..., None]) -> Callable[..., None]:
        _handlers[event_type] = fn
        return fn

    return register


def handle(event: dict) -> None:
    if event.get("trace"):
        trace.start(event["trace"])  # continue the trace of the request that caused this
    _handlers[event["type"]](key=event["key"], **event["payload"])


def publish(event_type: str, key: str, **payload) -> None:
    global _draining, _publisher
    event = {"type": event_type, "key": key, "payload": payload, "trace": trace.current()}
    if config.EVENT_BUS == "pubsub":
        if _publisher is None:
            from google.cloud import pubsub_v1

            _publisher = pubsub_v1.PublisherClient()
        _publisher.publish(config.PUBSUB_TOPIC, json.dumps(event).encode()).result(timeout=10)
        return
    _queue.append(event)
    if _draining:
        return
    _draining = True
    try:
        while _queue:
            handle(_queue.popleft())
    finally:
        _draining = False
        _queue.clear()


def decode_push(body: dict) -> dict:
    """Unwrap a Pub/Sub push request body into an event."""
    return json.loads(base64.b64decode(body["message"]["data"]))
