# WinterShield

A Delhi shelter requests 55 blankets. Under first come, first served, it gets zero. In our simulated shortage, WinterShield proposes 39. A coordinator can inspect who gains, who loses and how far volunteers would travel before approving the plan.

[Open the AWS app](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/) · [Health check](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/health) · [Demo transcript](docs/demo-transcript.md) · [Results](results/release/README.md)

## Try it

**Without an account**, open the AWS app and choose **How it works** or inspect [the NGO form](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/request). Submitting creates shared data. To try dispatch without changing the shared ledger, download [WinterShield-Preview.html](WinterShield-Preview.html) and open it locally. Its mock data resets on reload. Map tiles need internet access.

**For real local API calls**, use Python 3.12 and Node.js 22 or 24. Run these commands from the repository root in a macOS or Linux terminal. The release ZIP already contains both static exports, so you can skip the frontend build when using that ZIP.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-aws.txt
(cd frontend && npm ci && NEXT_PUBLIC_MODE=LIVE npm run build)
bash start-ubuntu.sh
```

Open the printed local address. The launcher tries another port if 8000 is busy. Keep this development server on loopback. The local LIVE badge means FastAPI is handling actions in memory. Restarting the process clears that data.

1. Select **Plan distribution** and generate a plan. Find S02 in the comparison table and inspect the high-priority coverage row.
2. Approve the plan. The dashboard moves 500 blankets into reserved stock. Switch roles to see volunteer tasks.
3. Return to the coordinator view and select **Demo → Run demo**. This starts a separate run. Two volunteers claim the same load. One receives HTTP 200 and the other receives a 409 conflict.
4. After pickup, the request drops from 50 to 40. In **Replanning**, inspect the 10 surplus blankets. To replay the return branch, mark the full load for return and confirm physical receipt of all 50.
5. Select **Dashboard → Reconcile**. Expect 75 available, 425 reserved, zero in transit and zero delivered. The sum stays at 500.

## What changes when stock runs short?

The [frozen Delhi replay](data/README.md) uses 10 shelters, 3 collection points and 15 volunteers. The blanket and jacket runs use separate inventories. First come, first served (FCFS) and OR-Tools CP-SAT receive the same snapshot. The solver maximizes minimum coverage first, then priority, then minimizes unit-metres and breaks ties deterministically. The coordinator makes the final decision.

| Blanket plan | FCFS | CP-SAT |
| --- | ---: | ---: |
| Minimum coverage among eligible shelters | 0% | 70.66% |
| Proposed units for Yamuna East | 0 of 55 | 39 of 55 |
| High-priority demand covered | 77.08% | 71.25% |
| Unmet units | 200 | 200 |
| Sum of straight-line trip distances | 97.764 km | 107.751 km |

The plan gives every eligible shelter a share. It also reduces high-priority coverage by 5.83 percentage points and adds 9.987 km. Both plans leave 200 requests for individual blankets unfilled. These are proposals in one simulation. [See both items and all 120 benchmark runs](results/release/solver/benchmark.md).

## AWS architecture

![WinterShield request flow from Next.js through API Gateway and Lambda to DynamoDB, with Cognito for team access](docs/architecture.svg)

The [Mumbai stack](infra/aws.yaml) runs FastAPI in a Lambda container behind API Gateway. Cognito identifies team members. A public NGO request enters a queue. The nearest on-duty area coordinator reviews it. [Area routing](AREA-TEAMS.md) uses simulated shelter locations and does not track people.

The [DynamoDB adapter](backend/wintershield/dynamo.py) checks versions before committing stock, task changes, an event and a retry receipt in one transaction. Pickup transfers custody. A changed request keeps collected units in transit until an approved handoff or physical return. Missing or stale forecast inputs place zones on hold for review.

## Reproduce the checks

After building the LIVE frontend, run the checks below in the activated Python environment. The browser suite needs the local server running in another terminal and Chrome installed. Set CHROME_BIN to a Chromium executable to override Chrome.

```bash
python -m pytest -q
python -m pytest -q --repository=dynamo -k 'not test_race_200_rounds_each and not test_1000_seeded_sequences'
python -m scripts.verify_emulator
python -m scripts.benchmark --output /tmp/wintershield-results
python scripts/aws_release.py package
(cd frontend && npm run check && npm run test:components)
(cd frontend && UI_URL=http://127.0.0.1:8000 NEXT_PUBLIC_MODE=LIVE npm test)
```

Use the launcher's actual port. See [release evidence](results/release/README.md) for scope and limitations. [Deployment instructions](AWS-START.md) are separate from local testing. The public health endpoint checks table access. A signed-in AWS operator can run the isolated write and read probe described in the release evidence.

**Scope.** This is a Winter Hacks 2026 prototype. Locations, demand and replay weather are simulated. Distance estimates use straight-line legs. The system has not been validated for emergency response.
