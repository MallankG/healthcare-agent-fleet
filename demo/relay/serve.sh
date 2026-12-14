#!/bin/sh
# Fresh stack for a demo take: in-memory backend on 8101 (reloads the demo
# story every time) and the production frontend on 3101. Stop: serve.sh stop
cd "$(dirname "$0")/../.." || exit 1
run=demo/relay/.run; mkdir -p "$run"
halt() { [ -f "$run/$1.pid" ] && pkill -P "$(cat "$run/$1.pid")" 2>/dev/null; [ -f "$run/$1.pid" ] && kill "$(cat "$run/$1.pid")" 2>/dev/null; rm -f "$run/$1.pid"; }
up() { for _ in $(seq 60); do curl -sf -o /dev/null "$1" && return 0; sleep 0.5; done; echo "not up: $1" >&2; exit 1; }
halt backend
[ "$1" = stop ] && { halt frontend; exit 0; }
sleep 0.5
(cd backend && AUTH_MODE=dev AUTH_JWT_SECRET=dev-secret-dev-secret-dev-secret-00 DEMO_DATA=true DB_BACKEND=memory EVENT_BUS=inline \
  CORS_ORIGINS=http://localhost:3101 exec nohup uv run --extra agent uvicorn app.main:app --port 8101) >"$run/backend.log" 2>&1 &
echo $! >"$run/backend.pid"
up http://localhost:8101/healthz
if ! curl -sf -o /dev/null http://localhost:3101/; then
  (cd frontend && NEXT_PUBLIC_API_URL=http://localhost:8101 npm run build >/dev/null && exec nohup npx next start --port 3101) >"$run/frontend.log" 2>&1 &
  echo $! >"$run/frontend.pid"
  for _ in 1 2 3; do (up http://localhost:3101/) 2>/dev/null && break; done
fi
