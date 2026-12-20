# WinterShield · CloudShell deployment in Mumbai

**Release scope** — The ZIP contains a compiled LIVE website, full source, test suite, AWS infrastructure and a deployment tool. No resources have been created in your account yet. Local demo commands still use a temporary in-memory ledger. Only the AWS entry point uses the shared DynamoDB table.

## 1. Deploy

1. Sign in to the intended AWS account and open [CloudShell in Mumbai](https://ap-south-1.console.aws.amazon.com/cloudshell/home?region=ap-south-1). Use a standard CloudShell environment with internet access and the AWS CLI v2.
2. Choose **Actions → Upload file** and select **WinterShield-AWS.zip**. Use a fresh extraction directory.
3. Run the commands below. The script shows the account ID and asks you to type it back before provisioning. Verify it locally. Never share tokens, passwords or access keys.

    cd ~
    unzip WinterShield-AWS.zip
    cd WinterShield-AWS
    python3 scripts/aws_release.py deploy

CloudShell runs the release script with Python 3. The website is already built. There is no local Node, Docker or pip installation step. The default stack is wintershield-mumbai in ap-south-1. A separate test environment can use a different WS_STACK set before every command. A different stack creates another set of billable resources.

The deployment identity needs permission to manage the CloudFormation resources in infra/aws.yaml, including creation and passing of the generated IAM roles. It also needs STS identity lookup, S3 object upload, CodeBuild start and read, ECR image lookup, Lambda invocation, DynamoDB backup and TTL inspection and Cognito user administration. Review the template with the account owner. Avoid root credentials. School or event sandboxes may block IAM creation, Cognito or privileged CodeBuild projects.

**Charges** — CodeBuild runs, ECR storage, DynamoDB requests and backups, logs, alarms, API requests, Lambda, user sign-ins and data transfer may incur charges. Set a budget alert in the AWS account. No fixed monthly price or free-tier eligibility is assumed.

## 2. Create sign-ins

After successful deployment, the tool prints the website, table and deployed image digest. Save the digest for rollback. Run these commands individually in the same directory. Each asks for a new private password twice without displaying it.

    python3 scripts/aws_release.py user coordinator
    python3 scripts/aws_release.py user V01
    python3 scripts/aws_release.py user V04

Use a unique password of 14–128 characters including a number, uppercase, lowercase and symbol. Usernames are case-sensitive. The script creates new users only. Additional volunteer names run from V01 to V15 and correspond to the frozen roster. Create a separate account for each coordinator, such as coordinator-kirtan. Never reassign a volunteer ID with outstanding custody. Existing user recovery is administrator-managed in Cognito. No public registration is enabled.

Open the printed Website URL. Choose **Sign in with Cognito**. Use separate browser profiles for multiple roles. Coordinators see the shared dashboard. Volunteers see their eligible and owned tasks. The sign-out button clears the session cookie and exits Cognito. The app uses a short-lived access token in a secure HttpOnly cookie. Sign back in after expiry. Group changes and revocation may take effect only when an issued token expires. The application does not expose refresh tokens to frontend code.

## 3. Verify before relying on it

    python3 scripts/aws_release.py status
    python3 scripts/aws_release.py check

The deploy command runs check automatically. The check performs two IAM-authorized Lambda calls against an isolated test partition. A deterministic one-unit test donation is submitted twice and must be counted once. Two ledger entries and 501 available units are expected there. The read call reconstructs the service and checks the ledger. It also solves a tiny CP-SAT model. The tool checks HTTPS health, rejects anonymous board access, looks for the sign-in page and checks point-in-time recovery and receipt TTL. The two calls may reuse a warm Lambda instance.

Validate the real login flow in your account. The first authenticated access initializes each item once. On a fresh stack, expect 500 available blankets against 700 requested and 180 jackets. Check the ledger after a page reload. Reconcile both items. Confirm that a volunteer cannot open coordinator data. For a full write test use a separate test stack, approve a plan, have V01 and V04 contest an eligible O1 task and check stock after pickup. Keep operational exercises separate from the main ledger.

**Isolated demo** opens the frozen browser demonstration. Its role switcher and reset only affect the training simulation. The guided race in that simulation does not write to AWS. Use the browser Back button to return to the shared workspace. Changes made in earlier local demos are not migrated.

## Architecture and data

- API Gateway serves HTTPS traffic to one Lambda container running the Next.js export and FastAPI through Mangum. No separate domain or CDN is required. The API validates the Cognito issuer, token signature, audience when present, client, token type, expiry and assigned group. Only the server chooses the database namespace.
- DynamoDB stores inventory, demand, tasks, plan drafts and approvals, forecast decisions, manual priorities and ledger entries. The stable main partitions are RUN#main#blanket and RUN#main#jacket. RUN#probe-v1#blanket is reserved for release verification. The table uses conditional writes and a version fence. Temporary idempotency records expire. The ledger keeps the original receipt for delayed retries.
- The initial dataset is simulated. Changing forecast source under Held zones applies to the selected item, clears manual priorities and invalidates old drafts. A failed or stale fetch can put scores on HOLD. Replay is dated 18 December 2026. If newer demand would put a report in the future relative to that replay, the report is preserved and mismatched forecast windows stay on HOLD. Fetch a fresh forecast or use a documented review.
- The cloud contract is available to a signed-in user at /openapi.json. The browser sends the session cookie and X-WS-Item. POST requests require the same Origin and JSON. POST /v1/forecast accepts source open or replay, request_id, expected_version for the shared configuration and reason. Demo headers are rejected.
- CloudFormation creates a private S3 build bucket, CodeBuild project, ECR repository, scoped runtime and build roles, Cognito pool, DynamoDB table, HTTPS API, Lambda and CloudWatch logging and alarm. The builder has no application table permission. It builds an x86_64 Python 3.12 image, verifies the pinned wheel hashes, runs a tiny solver check and pushes to ECR. Lambda deploys the image by digest. The build role is privileged for Docker. Limit who can start builds or modify sources.
- The service is designed for the small Delhi scenario. Full ledger and snapshot reads grow with history. Before large deployments add paged history and load tests. Avoid putting real recipient information into simulated records. The event log is append-only through the application. Privileged AWS administrators still control the underlying table. Configure stronger identity policies, incident notification and retention requirements before wider use.

## Troubleshooting and recovery

Use the output of status to find resources. On a failed build, open the printed CodeBuild link. For service errors, inspect CloudWatch log group /aws/lambda/wintershield-mumbai-web. The alarm is visible in CloudWatch and has no email recipient configured. If sign-in fails, verify the Cognito domain, username case, exactly one group and the callback URL. If CodeBuild or CloudFormation fails, check IAM restrictions and regional service quotas. Do not start multiple deployments simultaneously. A first-time CloudFormation rollback can leave retained resources. Review stack events and retained identifiers before retrying. Never delete a table just to clear a setup error.

To redeploy the packaged app, rerun deploy. When editing frontend source, first rebuild with npm ci and NEXT_PUBLIC_MODE=LIVE npm run build in frontend. Run Python tests from the project root. Keep the original image in ECR until the update is verified. A failed post-deploy check requires investigation and may need an explicit rollback.

    python3 scripts/aws_release.py rollback sha256:REPLACE_WITH_PREVIOUS_DIGEST

Rollback changes the image and leaves the current data in place. For a data incident, pause writes, restore the selected point in time to a new DynamoDB table, verify the keys, both main partitions and the ledger, and re-enable point-in-time recovery, deletion protection and expires_at TTL on the restored table. Update the existing CloudFormation stack with the same template and previous ReleaseDigest, supplying the restored table name as RestoredTable. Check the table name in status, rerun check, then reconcile both items before resuming. Never overwrite the original table. A restore drill in the target account is still required.

For shutdown, record table, pool, image and bucket IDs before removing the stack. The table, pool, image repository and build bucket are retained intentionally. Source objects expire after seven days. Images and backups can continue to incur charges until an account administrator reviews and removes them. Removing a stack and creating a new one does not automatically reconnect the retained table or pool.

## Developer verification

Use Python 3.12, a fresh virtual environment and the included LIVE export.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-aws.txt
    python -m pytest -q
    python -m pytest -q --repository=dynamo -k 'not race_200_rounds and not 1000_seeded_sequences'
    python scripts/aws_release.py package

For the disk check, start DynamoDB Local on port 18463 with a dedicated local database directory and -sharedDb. Use a private machine. Run python -m scripts.check_dynamo_local write. Stop and restart DynamoDB Local with the same directory. Run python -m scripts.check_dynamo_local read and python -m scripts.check_dynamo_race. These two utilities use only a loopback address and dummy credentials.

The original desktop/Ubuntu demo, standalone preview and design documentation remain available. Keep the development server on loopback. Do not expose scripts.web_demo on a public host.

Planning aid only. Not validated for medical or emergency use. All shelters, volunteers and demand are simulated.
