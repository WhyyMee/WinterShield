# WinterShield · NGO supply requests

This update includes the map fix. It targets the existing wintershield-mumbai stack in ap-south-1. The AWS sign-in page and its public /request form use the shared DynamoDB workspace. The isolated demo and standalone HTML preview keep their original behavior.

## Update from Ubuntu

Use the terminal where AWS CLI, Docker and Buildx worked for the map update. Download the ZIP into Downloads and extract into a fresh directory. A prebuilt LIVE frontend is included.

```bash
cd ~/Downloads
unzip WinterShield-Requests.zip
cd WinterShield-Requests
python3 update_requests.py --check
```

Confirm the printed account, region, site and stack. Save the rollback command printed by the check. If the check fails, stop and correct that error before continuing. Run the next command only for the intended account.

```bash
python3 update_requests.py
```

The script asks you to type the displayed account ID. It builds locally, checks OR-Tools, pushes a new ECR image and updates the stack. AWS charges can apply. It replaces application code, including any independent changes made after MapFix. It uses the existing table and Cognito pool. It does not reset demand or enroll users. The deployment checks write to an isolated probe workspace. They also check that /request is public and an unsigned /v1/notifications request gets HTTP 401. The checks do not submit an NGO request.

## Use the workflow

1. Open the printed website in a signed-out browser or private window. Choose **Request** beside **Sign in with Cognito**. The direct link is the same website followed by /request.
2. Enter the NGO name and organization email. Choose one of the 10 simulated shelters and enter extra blankets, jackets or both. Each quantity must be a whole number from 0 to 10,000. At least one must be positive. Save the receipt reference.
3. In the coordinator workspace open **Notifications**. The pending count refreshes every 30 seconds while the workspace is visible and every 10 seconds in the inbox. Use **Refresh** for an immediate check.
4. Choose **Review** to see the contact, quantities, affected tasks and proposed changes. Verify the NGO independently and check for duplicates. The form does not authenticate NGO identity. No email notification is sent.
5. **Reject** closes the request without changing demand. **Accept** adds all requested quantities to current demand in one transaction. If S02 has requested 55 blankets and the NGO needs 12 extra, the new total is 67. Approval does not reserve inventory or change completed deliveries. Affected active tasks may need review. Generate a fresh plan and approve separately.
6. Check the item tabs, ledger and reconciliation after accepting. If a conflict appears, close the review and reopen the latest request. If the network fails after approval, check Recently reviewed before trying again.

For a live walkthrough without changing demand, submit a clearly labeled test with an organization address you control and reject it. A reviewed record will remain. The app is a planning simulation. Do not enter beneficiary information.

## Operational details

The existing table stores inbox records under RUN#ngo-v1. Decisions remove the email from the current record. Pending records keep contact details until reviewed. Reviewed records have a 30-day expiry and the latest 20 appear in the inbox. DynamoDB TTL cleanup is asynchronous. Audit entries and deduplication receipts persist. Backup retention still applies. Submission limits are six per source IP per ten-minute window and 100 per hour across the site. A new submission with a new reference can still duplicate a need.

Rolling back the container version does not undo accepted demand revisions or delete pending records. Correct an erroneous acceptance through the coordinator demand revision form after reviewing active work and delivered quantities.

## Local verification for developers

From the extracted project root, with Python 3.12 and Node installed, run these commands. The backend tests use simulated AWS services. They do not need access to your live AWS account.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-aws.txt
python -m pytest -q
python -m scripts.export_intake
cd frontend
npm ci
npm run generate
npm run check
npm run test:components
NEXT_PUBLIC_MODE=LIVE npm run build
cd ..
python scripts/aws_release.py package
```

The intake contract is in docs/intake.json. Earlier test and benchmark logs in the project belong to their respective releases.
