# Release verification · 20 December 2026

| Check | Observed result |
| --- | --- |
| [Python](python.log) | 264 passed, two dependency deprecation warnings |
| [DynamoDB fixture](dynamo.log) | 260 passed, four long stress cases excluded, same two warnings. This overlaps the Python suite. |
| [Browser](browser.log) | All 32 Playwright cases passed on the local LIVE build, including mobile pickup, handoff, stale plan recovery, a two-claim race, return receipt, accessibility scans and the three field manual widths. |
| [Build](build.log) | MOCK and LIVE production exports, TypeScript, four component tests, AWS package validation and deployment script digest checks passed. |
| [Benchmark](solver/benchmark.md) | Both items, three cases each, 20 runs per case. All 120 runs reported OPTIMAL. Median blanket planning took 63.3 ms on a shared Linux host. |
| [Contested pickup](claim.json) | One winning claim, one conflict. The domain test also ran 200 rounds each at 2, 10 and 50 threads using in-memory storage. |
| [Local DynamoDB simulation](emulator.log) | After one donation and a retry, fresh clients saw 501 available at sequence 2. Two service instances produced 200 and 409, then reconciled at sequence 4. |

## What was tested

The [recording](../../docs/demo-transcript.md) uses a signed local API session and one frozen scenario. A separate volunteer trial precedes the guided race. The request change releases 25 uncollected units in addition to flagging ten surplus units already on the road. Returning the whole collected load adds 50 available units. The final stock check is 75 + 425 + 0 + 0 = 500.

The browser checks use an isolated response for public form submission. Map tests cover deterministic tiles and failure handling. Automated accessibility checks cover the tested screens and states only. The field manual now listens for operating-system motion changes and uses a higher-contrast night label. Its race test targets the component alert separately from the Next.js route announcer.

An initial concurrent Moto run failed inside its mutable in-memory store. The [emulator check](../../scripts/verify_emulator.py) serializes individual SDK calls to protect that store while the two service instances compete. It only demonstrates reads across clients in one process. The in-memory stress tests and actual local HTTP race run separately without this wrapper.

## Deployed checks

The [AWS landing page](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/) and public request form loaded. Fifteen blankets and five jackets displayed a total of 20. No request was submitted. The [health route](https://l947f5i3o6.execute-api.ap-south-1.amazonaws.com/health) returned `{"status":"ok","storage":"dynamodb"}`. In this source, that route calls DescribeTable. The public check cannot establish the deployed image version, a successful Cognito session, or durable writes.

With an authorized AWS CLI session for the existing Mumbai stack, run `python3 scripts/aws_release.py check` from the repository root. It invokes the isolated probe in the probe-v1 partition, performs a test write and read, then checks anonymous routes, recovery and TTL. It does not reset shared stock. This managed-service check was not run for this release.

Earlier results elsewhere in the repository describe prior revisions. The logs in this directory are the current local results. Paths have been shortened for portability.
