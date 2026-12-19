#!/usr/bin/env bash
# Run from an extracted copy, as a normal Ubuntu user.
set -Eeuo pipefail
cd -- "$(dirname -- "$0")"
root=$PWD
tools="$root/.ubuntu-tools"
mode=${1:---full}
case "$mode" in
  --full|--app-only) ;;
  --help|-h) echo 'bash setup-ubuntu.sh [--full | --app-only]'; exit 0 ;;
  *) echo "Unknown option: $mode" >&2; exit 2 ;;
esac
if [[ "$(uname -s)" != Linux || ! -r /etc/os-release ]]; then
  echo 'Run this installer inside Ubuntu.' >&2; exit 2
fi
. /etc/os-release
if [[ "$ID" != ubuntu ]]; then echo 'This installer targets Ubuntu.' >&2; exit 2; fi
if (( EUID == 0 )); then echo 'Use a normal account with sudo access. Do not run sudo bash.' >&2; exit 2; fi
case "$(dpkg --print-architecture)" in
  amd64) arch=x64 ;;
  arm64) arch=arm64 ;;
  *) echo 'Use a 64-bit amd64 or arm64 Ubuntu installation.' >&2; exit 2 ;;
esac
for f in requirements.txt requirements-aws.txt frontend/package-lock.json scripts/web_demo.py; do
  [[ -f "$f" ]] || { echo "Missing $f. Extract the full archive first." >&2; exit 2; }
done
trap 'echo "Installation stopped at line $LINENO. Correct the error above and rerun setup." >&2' ERR
echo "Setting up WinterShield on Ubuntu $VERSION_ID ($arch)"
sudo apt-get update
packages=(ca-certificates curl unzip git xz-utils python3 python3-venv libgomp1)
if [[ "$mode" == --full ]]; then packages+=(build-essential); fi
sudo apt-get install -y "${packages[@]}"
mkdir -p "$tools"
printf "%s\n" "*" > "$tools/.gitignore"
if [[ ! -e .venv ]]; then
  if command -v python3.12 >/dev/null && python3.12 -c 'import ensurepip, venv' 2>/dev/null; then
    python3.12 -m venv .venv
  else
    # Some Ubuntu releases use a different default Python. Keep it unchanged.
    python3 -m venv "$tools/bootstrap"
    "$tools/bootstrap/bin/python" -m pip install uv
    export UV_PYTHON_INSTALL_DIR="$tools/python"
    uv="$tools/bootstrap/bin/uv"
    "$uv" python install 3.12 --no-bin
    "$("$uv" python find --managed-python 3.12)" -m venv .venv
  fi
fi
if ! .venv/bin/python -c 'import sys; assert sys.version_info[:2] == (3,12) and sys.prefix != sys.base_prefix' 2>/dev/null; then
  echo 'Existing .venv is incompatible. Use a fresh extraction or move the old .venv aside.' >&2; exit 2
fi
export PATH="$root/.venv/bin:$PATH"
export NEXT_TELEMETRY_DISABLED=1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
python -c 'import fastapi,ortools,sys; print("Python",sys.version.split()[0],"FastAPI",fastapi.__version__,"OR-Tools",ortools.__version__)'
if [[ "$mode" == --app-only ]]; then
  test -s frontend/out/index.html
  test -s frontend/out/design.html
  echo 'Prebuilt demo ready. Run bash start-ubuntu.sh'
  exit 0
fi
python -m pip install -r requirements-aws.txt
python -m pip check
python -c 'import boto3,moto; print("boto3",boto3.__version__,"Moto",moto.__version__)'
# Install the Node 22 runtime under this project. Do not change system Node.
if [[ ! -x "$tools/node/bin/node" ]]; then
  temp=$(mktemp -d "$tools/download.XXXXXXXX")
  trap 'rm -rf -- "$temp"' EXIT
  base=https://nodejs.org/dist/latest-v22.x
  download() { curl --proto '=https' --proto-redir '=https' --fail --show-error --location --retry 3 --connect-timeout 25 --output "$2" "$1"; }
  download "$base/SHASUMS256.txt" "$temp/SHASUMS256.txt"
  file=$(awk -v arch="$arch" '$2 ~ ("^node-v22[.][0-9]+[.][0-9]+-linux-" arch "[.]tar[.]xz$") {print $2}' "$temp/SHASUMS256.txt")
  [[ "$file" =~ ^node-v22\.[0-9]+\.[0-9]+-linux-${arch}\.tar\.xz$ ]] || { echo "Could not identify the Node archive." >&2; exit 1; }
  download "$base/$file" "$temp/$file"
  awk -v f="$file" '$2 == f' "$temp/SHASUMS256.txt" > "$temp/check"
  (cd "$temp" && sha256sum --check check)
  mkdir "$temp/node"
  tar -xJf "$temp/$file" --strip-components=1 -C "$temp/node"
  mv -T "$temp/node" "$tools/node"
fi
export PATH="$tools/node/bin:$PATH"
node -e 'const [major,minor]=process.versions.node.split(".").map(Number); if (major!==22 || minor<16) throw Error("Expected Node 22.16 or later in the 22.x series"); console.log(process.version)'
npm --version
(
  cd frontend
  npm ci --include=dev --include=optional --no-audit --no-fund
  npm run check
  npm run test:components
  NEXT_PUBLIC_MODE=LIVE npm run build
  # Playwright installs system libraries via sudo and the browser as this user.
  sudo -v
  ./node_modules/.bin/playwright install --with-deps chromium
  node -e 'const {chromium}=require("playwright");chromium.launch({channel:"chromium"}).then(async b=>{console.log("Chromium",b.version());await b.close()}).catch(e=>{console.error(e);process.exitCode=1})'
)
python -m pytest -q
echo 'Development environment ready. Run bash start-ubuntu.sh'
