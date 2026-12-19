# Phase 0 design

**Target architecture.** Next.js on Amplify uses Cognito access tokens to call an API Gateway HTTP API. A FastAPI Lambda container handles commands, runs OR-Tools and writes DynamoDB. EventBridge invokes a forecast refresh handler with a service identity. CloudWatch records request IDs and transaction outcomes. Keep credentials, user tokens and raw personal data out of logs.

Use one table in one Region. A fresh demo seed gets a new run ID. Bind that ID to the server session so old commands cannot mutate a new seed. One active request per shelter and item. Use ISO 8601 timestamps with offsets, UTC storage and IST display. One unit consumes one carrying slot across both item types.

## DynamoDB keys

Both keys are strings. The first seven rows share partition key `RUN#<run>`. Records carry a numeric `version` starting at 1. In keys, angle brackets denote values. Never accept an actor or run ID from a command body.

| Sort key | Fields and access |
| --- | --- |
| `META` | Planning snapshot version, data/config IDs, scenario clock, live or replay mode |
| `POINT#<id>`, `ROUTE#<origin>#<shelter>` | Names, coordinates, zone, reachability and straight-line metres |
| `ZONE#<id>` | Aggregate vulnerability, last delivery, forecast inputs, source, fetch time, manual review and expiry |
| `STOCK#<origin>#<item>` | Net donations, available, reserved, in transit, delivered |
| `NEED#<shelter>#<item>` | Stable demand ID, requested total, delivered, committed, report time, revision |
| `VOL#<sub>` | Capacity, occupied slots and eligible routes |
| `TASK#<id>` | Parent, plan, immutable origin and item, destination, demand revision, quantity, owner, status, review flag |

| Additional partition key | Sort key | Purpose |
| --- | --- | --- |
| `PLAN#<run>#<id>` | `HEADER`, `INPUT`, `FCFS`, `OPT` | Versioned draft status plus frozen inputs and results. Only the header may change. |
| `CMD#<run>#<sub>` | `<request_id>` | Conditional receipt with canonical payload fingerprint, route and original response |
| `AUDIT#<run>#<request_id>` | `<sub>` | Append-only list of changes with target, actor, UTC time, reason, quantity, previous and new versions, request ID |

Query the run partition with strongly consistent, paginated reads. Read META before and after and retry if it changed. Filter the small demo task set server-side. No secondary index participates in correctness. A demand's **revision** changes only on a coordinator report. Its **version** also changes on commitments and deliveries, so one delivery cannot invalidate unrelated trips to the same shelter.

## Write protocol

1. Validate access token, scope, group and command. Use the verified subject for ownership. Check its receipt first. An identical retry returns the stored result even if the target version advanced. Reusing a UUID with changed input returns 409.
2. Read current state and check the target version. Zero permits creation only. Reduce changes per key. Require nonnegative integer buckets, `net_donations = available + reserved + in_transit + delivered`, `delivered + committed ≤ requested` and `occupied ≤ capacity`.
3. Use one TransactWriteItems call. Put version and business conditions directly on each update. Create the receipt and audit record with existence guards. Every planning input change increments META once, including a forecast failure or role capacity change. Draft creation checks META without advancing it.
4. On contention, reread the receipt and current target consistently. Retry transient transaction conflicts with bounded backoff. A losing claim returns 409 and the redacted current task. Never retry a stale command against a newer version automatically.

Preview freezes the clock, inputs and both outputs. Approval matches plan version, draft status, stored and live META and expiry. Expire at the earliest freshness or review boundary and use a fixed clock for labeled replay. Reserve stock and need and create open tasks in that same transaction. Keep unaffected commitments locked. Check that all remaining open loads can still fit eligible volunteers after each claim. Return a conflict if a claim would strand a load.

## Custody and the mandatory split

Claims occupy capacity. Release reopens the task with stock still reserved. Void releases uncollected stock and any occupied capacity. Pickup moves reserved stock into transit. A report revision blocks outdated pickups and handoffs. Preserve completed units first, then allocate the remaining need to collected loads, claimed loads and finally open loads in stable ID order. Void excess uncollected quantities, splitting a reservation if necessary. Keep the still-needed share committed during review. Held surplus consumes carrying capacity but no demand.

For the isolated 50-blanket test, reserve only A's 30. B remains open for 10. This is a ledger fixture independent of solver output.

| Command | Available | Reserved | In transit | Delivered |
| --- | ---: | ---: | ---: | ---: |
| Approve A, then claim | 20 | 30 | 0 | 0 |
| Pick up A | 20 | 0 | 30 | 0 |
| Revise A to 20, approve 20 for A and hold 10 | 20 | 0 | 30 | 0 |
| A accepts 20 | 20 | 0 | 10 | 20 |
| Branch 1 · approve B, then B accepts 10 | 20 | 0 | 0 | 30 |
| Branch 2 · instead mark 10 for return | 20 | 0 | 10 | 20 |
| Branch 2 · coordinator confirms origin receipt | 30 | 0 | 0 | 20 |

A split keeps the accepted or approved portion on the original task and creates a held child for the balance. Both retain owner, item and origin. Reassignment requires coordinator approval and current destination need. Only handoff or confirmed return frees collected capacity.

[AWS transaction semantics](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) · [HTTP API authorization](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html) · [Cognito access tokens](https://docs.aws.amazon.com/cognito/latest/developerguide/amazon-cognito-user-pools-using-the-access-token.html)
