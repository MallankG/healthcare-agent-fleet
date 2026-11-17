FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra agent --extra gcp
COPY app ./app
USER nobody
ENV PORT=8080
# One worker: Cloud Run scales by instance. Rate limiting and the inline event
# bus are per-process (see the ponytail notes in auth.py and events.py).
CMD ["sh", "-c", "exec /srv/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
