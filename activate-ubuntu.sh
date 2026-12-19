# Source this file from Bash in a new terminal for development.
root_ws="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ ! -x "$root_ws/.ubuntu-tools/node/bin/node" || ! -x "$root_ws/.venv/bin/python" ]]; then
  echo 'Run bash setup-ubuntu.sh first.' >&2
  unset root_ws
  return 1
fi
. "$root_ws/.venv/bin/activate"
export PATH="$root_ws/.ubuntu-tools/node/bin:$PATH"
export CHROME_CHANNEL=chromium
export CHROME_PATH="$(cd "$root_ws/frontend" && node -p 'require("playwright").chromium.executablePath()')"
export NEXT_TELEMETRY_DISABLED=1
export NEXT_PUBLIC_MODE=LIVE
unset root_ws
