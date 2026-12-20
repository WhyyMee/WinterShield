# AWS edition · release evidence

Local verification, 19 December 2026. The AWS account rollout has not been executed. Older Phase 4 results and pytest.log belong to earlier releases.

| Check | Observation |
|---|---|
| Journeys baseline | 196 tests passed, 1 warning |
| Full local suite with cloud dependencies | 223 passed, 2 deprecation warnings |
| Selected repository run using Moto | 219 passed, 4 deselected, 2 deprecation warnings |
| Component tests | 4 passed |
| TypeScript and LIVE Next export | Successful |
| CloudFormation | cfn-lint 1.64.0 passed for ap-south-1 |
| Lambda dependency check | Linux x86_64 wheel download and pip hash validation passed for Python 3.12 |
| Static browser check | Coordinator with a test identity viewed the ledger, switched items and reconciled both against DynamoDB Local |

The two pytest runs overlap. The standard run includes the 200-round claim races with 2, 10 and 50 threads and the 1,000 seeded sequences. Those four cases used memory only. The second run selected the DynamoDB fixture with Moto and omitted these four. Some tests are independent of the selected repository. Tokens in identity tests were signed with a disposable local key and the Cognito exchange was stubbed. The logs include upstream FastAPI telemetry and Starlette TestClient deprecation warnings.

## DynamoDB Local 1.25.1 on disk

The following results came from the isolated probe, first before and then after stopping and restarting the database process with the same data directory.

    {"phase": "write", "isolated": true, "available": 501, "ortools": "9.15.6755", "ok": true, "sequence": 2, "problems": []}
    blanket stock 500
    jacket stock 180
    {"phase": "read", "isolated": true, "available": 501, "ortools": "9.15.6755", "ok": true, "sequence": 2, "problems": []}
    blanket stock 500
    jacket stock 180

Two application instances raced to initialize a new partition and claim a task.

    Cold start and contested claim [200, 409] {'ok': True, 'sequence': 4, 'problems': []}

## Pending account verification

CloudShell deployment, AWS resource creation, CodeBuild image build, Lambda runtime, real Cognito redirects, managed DynamoDB, restore drill and public HTTPS verification require an authorized AWS account. The local Docker daemon was inaccessible. The full browser automation and Lighthouse suite was not rerun for this revision.
