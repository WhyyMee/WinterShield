# WinterShield demo transcript

The dispatch recording uses the local LIVE build with a signed FastAPI session and simulated requests. The AWS checks are identified separately.

**00:00**  Delhi shelters need 700 blankets. Relief teams have 500. Who gets a share?

**00:07**  Three collection points supply ten shelters in this simulated winter replay.

**00:13**  Coordinators can inspect the data behind each zone’s priority score.

**00:19**  The coordinator compares two plans using the same stock and requests.

**00:26**  The solver sets a minimum coverage floor before weighing priority and transport.

**00:33**  Blue shows first come, first served. Orange shows the optimized plan.

**00:39**  Minimum coverage rises to 70.66%. High-priority coverage falls by 5.83 points.

**00:47**  Yamuna East gets 39 of 55 requested blankets. Arrival order gave it none.

**00:54**  The coordinator approves the proposal. This reserves stock for pickup.

**01:00**  All 500 blankets are reserved. No delivery has been recorded yet.

**01:06**  Volunteers see eligible loads, pickup points and remaining capacity.

**01:12**  Claiming a task gives one volunteer control of the pickup.

**01:17**  In a fresh run, two volunteers will try to claim the same 50 blankets.

**01:25**  One claim succeeds. The other receives HTTP 409 with the updated task.

**01:32**  The winner picks up 50 blankets. The ledger now counts them in transit.

**01:38**  The shelter now needs 40 of the 50 blankets. Ten are surplus in transit.

**01:45**  Reconciliation still accounts for all 500 blankets, including the 50 in transit.

**01:52**  The audit trail records the revision, pickup and winning claim in order.

**01:58**  The coordinator reviews a proposed split. The carrier still holds all 50 blankets.

**02:05**  Here the coordinator chooses to return the entire load for redistribution.

**02:11**  Stock becomes available only when the collection point confirms receipt of all 50.

**02:17**  The ledger balances again. 75 available plus 425 reserved equals 500.

**02:24**  API Gateway routes requests to Lambda. DynamoDB commits the task and ledger together.

**02:34**  The AWS health check reached DynamoDB. We tested writes in a local emulator.

**02:44**  WinterShield helps relief teams keep track of supplies when plans change.

