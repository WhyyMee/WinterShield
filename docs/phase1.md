# WinterShield · Phase 1

**Simulated Delhi winter relief · 18 December 2026.** Planning only. No validated medical or emergency use.

## Run the benchmark

From the extracted `wintershield` directory, Python 3.12 can run the entire offline benchmark without installed dependencies or AWS credentials.

```sh
python3.12 -m scripts.generate_scenarios --check
python3.12 -m backend.wintershield.baseline
```

For one scenario use `--item blanket` or `--item jacket`. Use `--output /tmp/wintershield-run` to preserve the saved results when experimenting. For the complete test suite, install the dependencies in the next section. Run just the new checks with `python -m pytest -q tests/test_scoring.py tests/test_planning.py`.

| FCFS replay | Proposed / requested | High-priority coverage | Unmet | Trips | Distance |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Blankets](results/blanket_fcfs.json) | 500 / 700 | 185 / 240 (77.08%) | 200 | 15 | 97.764 km |
| [Jackets](results/jacket_fcfs.json) | 180 / 230 | 22 / 22 (100%) | 50 | 10 | 82.900 km |

In the blanket run, B02 receives zero because O1 and O2 are empty when its turn arrives. O3 has stock but cannot reach that shelter. In the separate jacket run, high-priority coverage is already at its ceiling. A fairness-first plan could reduce that figure. No optimizer comparison or timing is claimed.

Read [generation and scoring notes](data/README.md) for seeds, assumptions and the worked calculation. The [blanket snapshot](results/blanket_snapshot.json) and [jacket snapshot](results/jacket_snapshot.json) include every scenario input, weather, weights, review decisions and factor breakdown. The shared [feasibility checks](backend/wintershield/planning.py) validate both [FCFS](backend/wintershield/baseline.py) and future candidate trips before [measurement](backend/wintershield/metrics.py).

## Full tests and optional Phase 0 API preview

Only the offline pipeline makes proposals. The Phase 0 API still has no persistent writes, Cognito, live weather or AWS deployment. Protected calls with valid local credentials and payloads return HTTP 501.

From the extracted `wintershield` directory, use Python 3.12. The first installation needs the packages from PyPI or a local cache.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m backend.wintershield.api
```

Open [Swagger UI](http://127.0.0.1:8000/docs). Paste the printed volunteer key in **Authorize**. Try `POST /v1/tasks/claim` with this body.

```json
{
  "task_id": "T1",
  "request_id": "becb4877-83ad-4f0a-8190-92fa46cbcff9",
  "expected_version": 1,
  "reason": "Collect the simulated load"
}
```

Expect 501 with the volunteer key, 403 with the coordinator key, 401 without a key and 422 for a missing version with a valid volunteer key. Keys expire when the process stops. Never deploy this preview. The raw [contract](docs/openapi.json) and in-process tests work without a listening port or Swagger's CDN. Regenerate the contract after model changes with `python -m scripts.export_contract`.

## Where to work

| Path | Purpose |
| --- | --- |
| [backend/wintershield](backend/wintershield) | FastAPI routes and validated request and response models |
| [docs/design.md](docs/design.md) | DynamoDB records, transaction rules and the 50-unit example |
| [docs/risks.md](docs/risks.md) | Failure cases and acceptance checks |
| [infra/table.json](infra/table.json) | CloudFormation definition for one on-demand table, unprovisioned |
| [tests](tests) and [scripts](scripts) | Contract checks and reproducible OpenAPI export |
| [data](data) and [frontend](frontend) | Frozen inputs and Phase 4 UI boundary |

## Delivery order

1. Completed the frozen scenarios, scoring, replay and FCFS tests.
2. Implement the ledger, owner checks, retry receipts, concurrent claims and both reconciliation branches.
3. Add OR-Tools and compare both strategies on the same snapshot. Measure 20 plans and 20 replans.
4. Build Next.js coordinator and volunteer views with Leaflet, Recharts and a keyboard-accessible list.
5. Deploy the Lambda container, API Gateway, Cognito, DynamoDB, Amplify and scheduled forecast refresh. Capture real transaction evidence and CloudWatch logs.
6. Document measured results and limitations. Rehearse the 170-second demo.

The next milestone is Phase 2. Test the two surplus branches and the concurrent claim race against the ledger before wiring the UI.
