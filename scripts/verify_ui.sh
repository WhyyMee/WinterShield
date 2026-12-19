#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -c 'import ortools,fastapi' 
cd frontend
npm install --no-fund --no-audit
npm run generate
npm run check
export NEXT_TELEMETRY_DISABLED=1
status=0
for mode in MOCK LIVE; do
  export NEXT_PUBLIC_MODE=$mode
  echo "Checking $mode"
  npm run build
  (cd .. && exec python -m scripts.web_demo) >"server-$mode.log" 2>&1 &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  for i in {1..40}; do
    if curl -fsS http://127.0.0.1:8000/ >/dev/null 2>&1; then break; fi
    sleep .25
  done
  kill -0 "$server" || { cat "server-$mode.log"; exit 1; }
  npm test || status=1
  npm run audit:ui || status=1
  kill "$server"
  wait "$server" || true
  trap - EXIT
done
exit "$status"
