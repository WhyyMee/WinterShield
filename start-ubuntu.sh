#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -x .venv/bin/python || ! -s frontend/out/index.html || ! -s frontend/out/design.html ]]; then
  echo 'Run bash setup-ubuntu.sh from the extracted folder first.' >&2; exit 1
fi
exec .venv/bin/python - <<'PY'
import errno
import socket
import uvicorn
from scripts.web_demo import application

# Pass the bound socket through to avoid a check-then-bind race.
with socket.socket() as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    for port in (8000, 8001, 0):
        try:
            listener.bind(("127.0.0.1", port))
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE or port == 0:
                raise
            print(f"Port {port} is busy. Leaving that process alone.", flush=True)
    actual = listener.getsockname()[1]
    print(f"Dashboard  http://127.0.0.1:{actual}/", flush=True)
    print(f"Design     http://127.0.0.1:{actual}/design", flush=True)
    print(f"API docs   http://127.0.0.1:{actual}/docs", flush=True)
    config = uvicorn.Config(application(), host="127.0.0.1", port=actual)
    try:
        uvicorn.Server(config).run(sockets=[listener])
    except KeyboardInterrupt:
        pass
PY
