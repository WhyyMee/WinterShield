# WinterShield · Phase 3

Fictional relief scenarios only. Priority is for planning only and has no validated medical or emergency use.

## Local commands

Run from the extracted wintershield directory with Python 3.12.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m pytest -q
    python -m scripts.benchmark
    python -m scripts.seed_demo --reset --check
    python -m scripts.race_two_claims
    python -m scripts.seed_demo --reset

The last command starts a new in-memory run on 127.0.0.1:8000. Restart to reset. Use --item jacket for the other independent scenario. Copy the appropriate one-hour local token into /docs under Authorize. The printed approval is for the initial FCFS demo only. For CP-SAT, follow the sequence below. Inspect /v1/stock, /v1/requests, /v1/tasks, /v1/reconcile and /v1/ledger. Reuse a UUID only to retry identical JSON. Get the latest version after any conflict. Use /v1/tasks/resolve to approve redirection and /v1/tasks/confirm-return to attest to receipt at the original collection point.

No worker persistence or hosted authentication is enabled by this local command. Do not expose the demo listener. Local keys are random per process. The imported ASGI app has an empty repository and no token issuer endpoint. For integration inject the verifier and service explicitly. The legacy positional key-map factory only constructs the original preview for regression checks and cannot access live state.

## Compare and approve

The demo is a SIMULATED REPLAY for 18 December 2026. Use the dispatcher token at http://127.0.0.1:8000/docs. Select a single item in the matching demo. The imported unseeded app has no scenario.

1. GET /v1/plans/compare?item=blanket. Inspect the sequence, held requests, infeasible routes, F10 comparison and S02. There is no write.
2. POST /v1/plans/preview with the following body. Replace 15 with the sequence you just read. Generate a fresh UUID per distinct command. Use purpose replan for a revision.

       {"request_id":"9363c926-e236-46e5-85dc-981988020372","expected_version":15,"reason":"Check replay against FCFS","item":"blanket","purpose":"initial"}

3. Review the result. A nonempty proposal records a versioned DRAFT and its receipt. The returned sequence is the input version. Approval uses draft.snapshot_version. If draft is null, review the status before retrying. A draft by itself leaves inventory and existing tasks unchanged.
4. POST /v1/plans/approve using a new request_id, reason, plan_id from draft.plan_id, expected_version from draft.version and snapshot_version from draft.snapshot_version. The coordinator reserves stock and creates OPEN tasks in one transaction. A stale version returns 409. Refresh the comparison after any intervening command.
5. GET /v1/reconcile. Approval does not count as pickup or handoff. Proposed carriers are feasibility witnesses. Volunteer ownership begins with claim.

## Model and reproducibility

- backend/wintershield/replanning.py reads one audited Phase 2 snapshot. It removes all reserved and collected units from free stock, counts outstanding commitments and uses the original Phase 1 make_snapshot builder. Open, indivisible loads across items are packed first against free slots. Completed deliveries remain fixed. The replay uses its fixed clock for delivery recency. Reports later than that clock require a new replay or live clock integration.
- backend/wintershield/compare.py serializes once and passes independent decodes of the same bytes to both planners. input_sha256 covers the entire snapshot file, including snapshot_id. The internal Phase 1 snapshot_id omits itself. Read results/phase3/{blanket,jacket}/{planning,reduction,cancellation}/snapshot.json, fcfs.json, optimized.json and comparison.json. Each comparison includes the per-shelter deltas, confirmed deliveries, existing commitments and shortage reasons. A held score stays null. Manual scores require a documented override via make_snapshot. The planning API reads the frozen replay and keeps zone editing disabled.
- backend/wintershield/optimizer.py creates integer flows only on reachable eligible pairs. For each origin, free units and free carrying slots independently bound total flow. A carrier serves one origin, can split its capacity across several trips, and uses one slot per unit. Since new loads split into whole units and all carriers at the origin share the same reachability, any aggregate flow within the slot bound can be packed. Each trip passes Phase 1 Limits.consume. If trips become indivisible or volunteers have different routes, change the model.
- Open need equals requested minus confirmed minus committed. The planner maximizes integer t in [0, 10000] with (committed + proposed) × 10000 ≥ t × (requested − confirmed) for eligible shelters with outstanding units. Floor division is used only to report realized basis points. Next maximize score × 100 rounded to the nearest integer, halves up, times units. Then minimize unit-metres, using Phase 1 haversine metres rounded once per pair by Python round (ties to even). Last minimize the weighted sum of 1-based ranks in sorted origin and shelter order. Each proven optimum is locked before continuing.
- Stable rank sums can tie. Repeatability also relies on ordered construction, one worker, seed 20261218 and the pinned solver. Single-worker search can cost speed. Wall-time cutoffs can change partial results. Each stage defaults to 2 seconds. Configure create_app(stage_seconds=...) or python -m scripts.benchmark --stage-seconds 2. A feasible unproven stage stops the sequence and returns PARTIAL, not proven optimal. An UNKNOWN later stage retains a prior feasible incumbent as partial. No feasible result returns UNCHANGED with the last approved plan if any and retry enabled. The service writes nothing on this path.
- Phase 1 high-priority coverage measures newly proposed units divided by total requests scoring at least 70, or N/A if empty. Confirmed and committed quantities are separate. Unmet units remove both and the proposal. F10 distance sums one straight-line leg per proposed trip. Stage 3 charges metres for each unit. More trips can increase F10 distance even if unit-metres fall. Neither represents road travel. The coverage floor takes precedence over high-priority totals.

## Replanning and benchmark scope

scripts/replan_cases.py uses the Phase 2 service in a fresh in-memory run. S03 receives 10, S04 has 10 claimed and S08 has 10 open. In the reduction case S01 has 30 blankets or 18 jackets picked up, then revises its total to 20 or 8. The affected view proposes reconfirming that amount. Surplus stays in custody. Redirect suggestions use eligible residual gaps in descending priority and shelter order, with physical return for any leftover. They are separate from the free-stock CP-SAT plan. Use coordinator tasks/resolve for each decision with current destination versions and the current task or split child's ID. Refresh after every change. A physical return needs confirmation at the origin. In the alternative cancellation case the volunteer releases before pickup. The load reopens and remains reserved. No automatic redistribution occurs.

The benchmark runs 20 comparisons per item and case. Each comparison includes projection, FCFS, CP-SAT, packing and reporting. It excludes fixture creation, cold imports, HTTP, disk writes and cloud calls. The recorded run used a shared Mac. Inspect results/benchmark.json for samples, one output hash count per case, status counts and environment. results/benchmark.md gives the nearest-rank p95, median, maximum and F10 table. The benchmark rejects any ledger change or failure to reconcile. Fresh service runs issue fresh audit and task identifiers. Inputs and allocation decisions are reproducible.

## Deployment limits

The seeded demo has a fixed roster and small data. Packing many outstanding indivisible tasks can be expensive and a fragmented roster can require coordinator review. Phase 2 limits a draft to 90 lines. Build the Lambda image with Python 3.12 and Linux wheels for the target CPU. Run an import and solve inside that image, then measure cold start, peak memory and the full four-stage timeout budget with real storage. Mac timings do not predict cloud latency.

## Semantics

- Each accepted command creates exactly one permanent ledger event with a sequence, root target versions, actor, role, UTC timestamp, reason, quantity, UUID and full postimages of changed records. The task ID is null for aggregate commands. Every record changes version at most once per command. Zero is the expected version for a new record. A demand report records the new requested total. The ledger stores every affected task in changes.
- Transaction.get and Transaction.put implement versioned access inside Repository.transaction. Service verifies balances, custody, capacity and commitments before commit. Memory holds one lock per transaction. DynamoDB uses strongly consistent reads fenced by a sequence row, conditional writes on every entity, an append-only event and a TTL receipt. The permanent event can recover an original result after TTL cleanup. UUID reuse by another actor or for a different payload fails. No credential is stored in the ledger.
- The seed uses FCFS. Preview creates a new CP-SAT draft. Drafting has no inventory effect. Any subsequent command, including another draft, invalidates that snapshot. Approval validates all version references, route eligibility, stock and uncommitted demand together. Pending tasks do not reserve carrying slots until claimed. A volunteer can hold multiple tasks within capacity. A proposed carrier is never the owner until a successful claim.
- Revisions preserve delivered units. Allocate remaining commitments first to collected, then claimed, then open loads in stable task order. Excess uncollected stock becomes available. A collected load still uses capacity while under review or returning. To reconcile 30 collected for A after A reduces to 20, approve 20 to the original demand using its current version. The remaining 10 become a linked review task. Handoff the 20 with the latest revision. Approve a new destination for 10 or mark return pending, then confirm physical receipt. Only an origin-matched coordinator confirmation restores free units.
- Pending returns cannot be redirected. An accepted partial handoff creates a review child for the balance. Claims that lose contention receive the current task with owner redacted. Service authorization is independent of HTTP. Board, map and forecast-related stubs remain HTTP 501.

## Repository tests

    python -m pip install -r requirements-aws.txt
    python -m pytest -q --repository=dynamo

The explicit second command selects moto for the same service and HTTP suite. It requires boto3 and moto. The stress suite is intentionally expensive. For a shorter smoke test use python -m pytest -q --repository=dynamo -k worked_example. The default run uses memory and includes a wire-request double. A double cannot establish DynamoDB behavior. Run the direct service race with python -m scripts.race_two_claims. Test actual AWS transactions and Cognito separately before deployment.

For deployment inject Service(DynamoRepository(low_level_client, table_name, fresh_run_id)) into create_app with a CognitoVerifier supplied with a real access-token verification function. The stub rejects every token until configured. Provision infra/table.json with TTL enabled. Use a fresh run ID for a reset. The global sequence serializes each run and can become a hot key. Record size, transaction size, snapshot reads, an unpaginated HTTP ledger and full replay constrain scale. The coordinator represents the collection point. Route policies come from the seed. Phase 3 checks packing of unclaimed loads against the current roster. The original design notes describe the target architecture. This implementation uses a single run partition with ROW#, META, IDEM# and EVENT# keys.

## Verification scope

Run python -m scripts.export_contract to regenerate the live OpenAPI document. The suite checks the live and preview schemas independently in tests/test_contract.py. The packaged pytest.log records the local run. The default suite uses the in-memory repository and a DynamoDB request double. Live AWS, Cognito and Moto require separate verification.
