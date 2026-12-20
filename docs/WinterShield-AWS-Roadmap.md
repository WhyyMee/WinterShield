# WinterShield · AWS release roadmap
19 December 2026 · Baseline WinterShield-Journeys.zip

## 1. Freeze and verify the existing release
Preserve the original archive. Check the FastAPI tests, TypeScript project, component tests and static export. Compare frozen data, weights and optimizer files byte for byte before delivery. Isolate any test failures from deployment issues.

## 2. Make the operations ledger durable
Use the existing DynamoDB repository and conditional transactions. Keep a stable namespace for each item. Bootstrap exactly once, protect against duplicate writes, and retain the ledger independently of expiring idempotency records. Test reopening the service, conflicts, task ownership and reconciliation. Preserve the original local demo as a separate environment.

## 3. Protect access
Use Cognito with administrator-provisioned identities. Enforce roles and ownership on the server. Remove demo credentials and reset privileges from the operational web app. Reject cross-environment inputs and invalid identity tokens. Keep the simulation clearly labeled.

## 4. Build and provision
Package the Next.js export, FastAPI and OR-Tools for Lambda with an HTTPS API Gateway entry point. Use CloudFormation for reproducible resources, an AWS-hosted build, ECR images, scoped IAM permissions, logs and an on-demand DynamoDB table with point-in-time recovery. Prefer Mumbai (ap-south-1) unless an authenticated account owner selects another supported region.

## 5. Verify the AWS release
Check account, region and estimated cost exposure before provisioning. Test HTTPS, sign-in, anonymous denial, a duplicate request, competing claims, reconciliation and persistence across separate compute instances. Verify backup status, review logs and document rollback. Keep synthetic test runs isolated from the main ledger.

## Acceptance
Local tests and emulators provide evidence for the code only. Record AWS stack identifiers, endpoint, actual health and persistence checks before declaring an AWS rollout complete. A release with no known blocking errors still needs monitoring, recovery drills and an owner for access management.
