"""Settings, read once from the environment. Defaults are the production-safe
choice; local development opts out explicitly (see .env.example)."""
import os


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


# A public demo: anyone can open it and pick a synthetic person, with no real
# sign-in. This one switch turns on the demo settings and refuses anything that
# could hold real data. Data lives in memory and is rebuilt on every restart.
PUBLIC_DEMO = _get("PUBLIC_DEMO", "false") == "true"
if PUBLIC_DEMO:
    for name, value in {"AUTH_MODE": "dev", "DB_BACKEND": "memory", "EVENT_BUS": "inline", "DEMO_DATA": "true"}.items():
        if os.environ.setdefault(name, value) != value:
            raise RuntimeError(f"PUBLIC_DEMO=true needs {name}={value}")
    if _get("FHIR_BASE_URL") or _get("WORKERS_ENABLED", "false") != "false":
        raise RuntimeError("PUBLIC_DEMO=true runs on in-memory data only, with background workers off")

AUTH_MODE = _get("AUTH_MODE", "oidc")  # oidc | dev
AUTH_JWT_SECRET = _get("AUTH_JWT_SECRET")  # dev mode only
OIDC_ISSUER = _get("OIDC_ISSUER")
OIDC_AUDIENCE = _get("OIDC_AUDIENCE")
OIDC_JWKS_URL = _get("OIDC_JWKS_URL")
OIDC_ROLE_CLAIM = _get("OIDC_ROLE_CLAIM", "role")
# Google-signed tokens from this service account are the `system` principal
# (Pub/Sub push, Cloud Scheduler).
INTERNAL_INVOKER_SA = _get("INTERNAL_INVOKER_SA")
INTERNAL_AUDIENCE = _get("INTERNAL_AUDIENCE")

DB_BACKEND = _get("DB_BACKEND", "firestore")  # firestore | memory
FHIR_BASE_URL = _get("FHIR_BASE_URL")  # empty => in-memory scheduling (dev/test only)
FHIR_AUTH = _get("FHIR_AUTH", "google")  # google | none | smart
# How this site codes the service on a Slot (Slot.serviceType.coding.system).
FHIR_SERVICE_SYSTEM = _get("FHIR_SERVICE_SYSTEM", "https://relay.example/fhir/service")
SMART_TOKEN_URL = _get("SMART_TOKEN_URL")
SMART_CLIENT_ID = _get("SMART_CLIENT_ID")
SMART_KEY_ID = _get("SMART_KEY_ID")
SMART_PRIVATE_KEY = _get("SMART_PRIVATE_KEY")  # PEM, from a secret, never from a file in the repo
SMART_SCOPE = _get("SMART_SCOPE", "system/Slot.rs system/Schedule.rs system/Appointment.cruds")
EVENT_BUS = _get("EVENT_BUS", "pubsub")  # pubsub | inline
PUBSUB_TOPIC = _get("PUBSUB_TOPIC")  # projects/<p>/topics/workflow-events

SITE_TZ = _get("SITE_TZ", "America/New_York")  # the clinic's timezone; slot times are local to it
# Background work (recovery steps, reminders, overdue reviews, stock checks).
# Off by default so nothing runs, or costs, until someone turns it on.
WORKERS_ENABLED = _get("WORKERS_ENABLED", "false") == "true"
# Load the demo story (app/demo.py) into the in-memory stores at startup. Dev only.
DEMO_DATA = _get("DEMO_DATA", "false") == "true"
# Local stacks have no Cloud Scheduler: run the background tick in-process every N seconds.
DEV_TICK_SECONDS = int(_get("DEV_TICK_SECONDS", "0"))
RATE_LIMIT_PER_MIN = int(_get("RATE_LIMIT_PER_MIN", "120"))  # per signed-in user, all routes
CHAT_LIMIT_PER_MIN = int(_get("CHAT_LIMIT_PER_MIN", "10"))  # per patient; each turn costs model calls
IP_LIMIT_PER_MIN = int(_get("IP_LIMIT_PER_MIN", "600"))  # per client address; generous, many users share one
AUTH_FAIL_LIMIT_PER_MIN = int(_get("AUTH_FAIL_LIMIT_PER_MIN", "20"))  # rejected tokens per address
# Proxies between the client and this process that append to X-Forwarded-For:
# 1 on Cloud Run directly, 2 behind the load balancer. 0 = use the socket address.
TRUSTED_PROXY_HOPS = int(_get("TRUSTED_PROXY_HOPS", "0"))
CORS_ORIGINS = [o for o in _get("CORS_ORIGINS").split(",") if o]
# Lite model: the free tier allows far more requests per day than the full flash models.
AGENT_MODEL = _get("AGENT_MODEL", "gemini-3.1-flash-lite")
# Caps on Gemini calls for the whole process (one chat turn is usually 2-3 calls).
# Keep them under the API key's free-tier quota so users get a polite "busy" reply, not errors.
MODEL_CALLS_PER_MIN = int(_get("MODEL_CALLS_PER_MIN", "12"))
MODEL_CALLS_PER_DAY = int(_get("MODEL_CALLS_PER_DAY", "400"))
GCP_PROJECT = _get("GOOGLE_CLOUD_PROJECT")
GCP_LOCATION = _get("GOOGLE_CLOUD_LOCATION", "us-central1")
AGENT_ENGINE_ID = _get("AGENT_ENGINE_ID")  # set => managed sessions + Memory Bank
MODEL_ARMOR_TEMPLATE = _get("MODEL_ARMOR_TEMPLATE")  # projects/<p>/locations/<l>/templates/<t>

if AUTH_MODE == "dev" and len(AUTH_JWT_SECRET) < 32:
    raise RuntimeError("AUTH_MODE=dev needs AUTH_JWT_SECRET of at least 32 characters")
if AUTH_MODE == "oidc" and not (OIDC_ISSUER and OIDC_AUDIENCE and OIDC_JWKS_URL):
    raise RuntimeError("AUTH_MODE=oidc needs OIDC_ISSUER, OIDC_AUDIENCE and OIDC_JWKS_URL")
if AUTH_MODE not in ("dev", "oidc"):
    raise RuntimeError(f"unknown AUTH_MODE {AUTH_MODE!r}")
if FHIR_BASE_URL and FHIR_AUTH not in ("google", "none", "smart"):
    raise RuntimeError(f"unknown FHIR_AUTH {FHIR_AUTH!r}")
if FHIR_BASE_URL and FHIR_AUTH == "smart" and not (SMART_TOKEN_URL and SMART_CLIENT_ID and SMART_PRIVATE_KEY):
    raise RuntimeError("FHIR_AUTH=smart needs SMART_TOKEN_URL, SMART_CLIENT_ID and SMART_PRIVATE_KEY")
if DEMO_DATA and AUTH_MODE != "dev":
    raise RuntimeError("DEMO_DATA is for local development (AUTH_MODE=dev) only")
if DEV_TICK_SECONDS and AUTH_MODE != "dev":
    raise RuntimeError("DEV_TICK_SECONDS is for local development (AUTH_MODE=dev) only")
