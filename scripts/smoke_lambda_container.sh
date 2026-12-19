#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v docker >/dev/null || ! docker info >/dev/null; then
  echo 'Docker engine unavailable or inaccessible. Lambda smoke test NOT RUN.' >&2
  exit 2
fi
image=wintershield-lambda:smoke
docker build --platform "${LAMBDA_PLATFORM:-linux/arm64}" --provenance=false -t "$image" -f infra/Dockerfile.lambda .
docker run --rm --platform "${LAMBDA_PLATFORM:-linux/arm64}" --entrypoint python "$image" -c '
import ortools
from ortools.sat.python import cp_model
m=cp_model.CpModel()
x=m.new_int_var(0,5,"x")
m.add(2*x<=7)
m.maximize(x)
s=cp_model.CpSolver()
s.parameters.num_workers=1
assert s.solve(m)==cp_model.OPTIMAL and s.value(x)==3
print("OR-Tools",ortools.__version__,"OPTIMAL",s.value(x))
'
docker image inspect "$image" --format 'Image size {{.Size}} bytes'

