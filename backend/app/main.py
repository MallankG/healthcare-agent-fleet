import json
import logging
import threading

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, seed, trace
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

app = FastAPI(title="Hygieia", version="0.2.0")
app.include_router(router)
if config.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["Authorization", "Content-Type"]
    )



@app.middleware("http")
async def _trace_request(request: Request, call_next):
    trace.start(request.headers.get("x-cloud-trace-context"))
    return await call_next(request)


for exc, status in ((NotFound, 404), (Conflict, 409), (RuleViolation, 422)):

    def _handler_for(status: int):
        async def handle(_: Request, e: Exception) -> JSONResponse:
            # NotFound messages can carry an ID the caller should not learn about.
            return JSONResponse({"detail": "not found" if status == 404 else str(e)}, status_code=status)

        return handle

    app.add_exception_handler(exc, _handler_for(status))

if config.DB_BACKEND == "memory" and not config.FHIR_BASE_URL:
    seed.memory()  # local development: start with the synthetic baseline

if config.DEV_TICK_SECONDS:

    def _dev_tick() -> None:
        try:
            run_tick()
        except Exception:
            logging.getLogger("tick").exception("dev tick failed")
        timer = threading.Timer(config.DEV_TICK_SECONDS, _dev_tick)
        timer.daemon = True
        timer.start()

    _dev_tick()
