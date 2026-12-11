import json
import logging
import threading

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, ratelimit, seed, trace
from .errors import Conflict, NotFound, RuleViolation
from .routes import router, run_tick


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        msg = record.getMessage()
        try:
            payload = json.loads(msg)
            payload = payload if isinstance(payload, dict) else {"message": msg}
        except ValueError:
            payload = {"message": msg}
        return json.dumps({"severity": record.levelname, "logger": record.name, **trace.log_fields(), **payload})


_handler = logging.StreamHandler()
_handler.setFormatter(_JsonFormatter())
logging.basicConfig(level=logging.INFO, handlers=[_handler], force=True)
logging.getLogger("httpx").setLevel(logging.WARNING)  # request URLs can carry identifiers

app = FastAPI(title="Relay", version="0.2.0")
app.include_router(router)
if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["Authorization", "Content-Type"]
    )



def client_address(request: Request) -> str:
    """The address of the real client. X-Forwarded-For is client-controlled
    except for the entries our own proxies append, so count from the right."""
    hops = config.TRUSTED_PROXY_HOPS
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if hops and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def _edge(request: Request, call_next):
    trace.start(request.headers.get("x-cloud-trace-context"))
    if request.url.path == "/healthz" or request.method == "OPTIONS":
        return await call_next(request)
    ip = client_address(request)
    # 1) overall per-address ceiling  2) an address that keeps sending bad
    # tokens is cut off before it reaches token verification again.
    wait = ratelimit.wait_seconds(f"ip:{ip}", config.IP_LIMIT_PER_MIN) or ratelimit.exhausted(
        f"authfail:{ip}", config.AUTH_FAIL_LIMIT_PER_MIN
    )
    if wait:
        return JSONResponse({"detail": "rate limit exceeded"}, status_code=429, headers=ratelimit.retry_after(wait))
    response = await call_next(request)
    if response.status_code == 401:
        ratelimit.wait_seconds(f"authfail:{ip}", config.AUTH_FAIL_LIMIT_PER_MIN)
    return response


for exc, status in ((NotFound, 404), (Conflict, 409), (RuleViolation, 422)):

    def _handler_for(status: int):
        async def handle(_: Request, e: Exception) -> JSONResponse:
            # NotFound messages can carry an ID the caller should not learn about.
            return JSONResponse({"detail": "not found" if status == 404 else str(e)}, status_code=status)

        return handle

    app.add_exception_handler(exc, _handler_for(status))

if config.DB_BACKEND == "memory" and not config.FHIR_BASE_URL:
    seed.memory()  # local development: start with the synthetic baseline
    if config.DEMO_DATA:
        from . import demo

        demo.load()

if config.DEV_TICK_SECONDS and config.WORKERS_ENABLED:

    def _dev_tick() -> None:
        try:
            run_tick()
        except Exception:
            logging.getLogger("tick").exception("dev tick failed")
        timer = threading.Timer(config.DEV_TICK_SECONDS, _dev_tick)
        timer.daemon = True
        timer.start()

    _dev_tick()
