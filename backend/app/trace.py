"""Request correlation. Cloud Run passes a trace header; putting the trace on
every log line lets Cloud Logging group a request with the workflow steps and
agent actions it caused. Events carry the trace across Pub/Sub."""
import contextvars
import uuid

from . import config

_trace: contextvars.ContextVar[str] = contextvars.ContextVar("trace", default="")


def start(header: str | None = None) -> str:
    trace_id = (header or "").split("/")[0] or uuid.uuid4().hex
    _trace.set(trace_id)
    return trace_id


def current() -> str:
    return _trace.get()


def log_fields() -> dict:
    t = _trace.get()
    if not t:
        return {}
    name = f"projects/{config.GCP_PROJECT}/traces/{t}" if config.GCP_PROJECT else t
    return {"logging.googleapis.com/trace": name}
