#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [[ -f .venv/bin/activate ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

API_PORT=5409
FE_PORT=5173

if lsof -iTCP:"$API_PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "[warn] port $API_PORT already in use; reuse existing API or free the port first"
else
  echo "[1/2] Starting web_api on 127.0.0.1:$API_PORT ..."
  PYTHONPATH="$ROOT" python -m web_api --host 127.0.0.1 --port "$API_PORT" &
  API_PID=$!
  cleanup() {
    kill "$API_PID" 2>/dev/null || true
  }
  trap cleanup EXIT INT TERM
  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:$API_PORT/api/health" >/dev/null 2>&1; then
      echo "[ok] API healthy"
      break
    fi
    sleep 0.3
  done
fi

echo "[2/2] Starting sau_frontend on 127.0.0.1:$FE_PORT ..."
cd "$ROOT/sau_frontend"
if [[ ! -d node_modules ]]; then
  npm install
fi
if lsof -iTCP:"$FE_PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "[warn] port $FE_PORT already in use"
fi
npm run dev -- --host 127.0.0.1 --port "$FE_PORT"
