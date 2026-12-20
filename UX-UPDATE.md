# WinterShield Motion

This release builds on WinterShield Areas. Open WinterShield-Preview.html in a desktop browser for a local dashboard with mock data. It runs without an AWS session. The public entry and request pages ship separately in the website. An internet connection is needed for map tiles. The shelter list remains available if tiles fail.

## Try the changes

1. Scroll past the lake on the sign-in page. Snow and scenery move at different speeds. Open **How it works** and select each role to learn what happens to a request.
2. Choose **Request** and enter both item quantities. The total updates before submission. Submitting on AWS creates a real pending request. Save the reference using **Copy reference**.
3. On the dashboard, use **Inventory**, **Demand** and **Priorities** to move directly to the corresponding section. The arrow returns to the controls. On a phone, each collection point shows all four stock counts.
4. Use the pause icon to turn off scenery and entrance effects. The setting persists in this browser when local storage is available. The system reduced-motion preference takes precedence. Snow pauses when the scene leaves the viewport or the tab is hidden.

## Existing Mumbai deployment

The package includes a LIVE export. The existing updater needs an authorized AWS CLI profile and Docker with Buildx on the same machine. No CloudShell or CodeBuild is required. Check for any newer changes to the deployed application before replacing its image. Use a role scoped to this deployment. Keep the rollback command printed by the preflight.

```bash
cd ~/Downloads
unzip WinterShield-Motion.zip
cd WinterShield-Motion
python3 scripts/aws_release.py package
python3 update_requests.py --check
```

If preflight passes and the stack and current image match your deployment, publish with the existing updater. It prompts for the displayed account ID and can incur AWS charges.

```bash
python3 update_requests.py
```

This replaces the application image, including the public page rendered by backend/wintershield/cloud.py. It preserves the existing Cognito sign-in flow, hosted password form, team assignments, DynamoDB ledger and optimization logic. No user enrollment, data reset or infrastructure template changes are needed. The original updater retains its areas- image tag prefix. After deployment, reload the root URL in a private window and verify the guide, public form, coordinator dashboard and volunteer sign-in. Use a test environment for submissions.

## Local verification

From the extracted directory, use Python 3.12 in a virtual environment.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-aws.txt
python -m pytest -q
python -m scripts.web_demo
```

The local server opens the dashboard at http://127.0.0.1:8000/ using signed development tokens. Inspect /welcome.html and /request.html directly. The local demo lacks the AWS sign-in routes and public submission service. Motion tests intercept the submission with an isolated response.

With Chrome installed and the server still running, open another terminal in the extracted folder.

```bash
cd frontend
npm ci
npm run check
npm run test:components
NEXT_PUBLIC_MODE=LIVE npm test -- tests/motion.spec.ts tests/dispatch.spec.ts tests/map.spec.ts
```

## Rebuilding after a source change

Run from frontend. Keep the old export until the new builds pass. The separate HTML preview uses the optional esbuild tool. Its frozen data and images are embedded.

```bash
set -e
npm ci
npm install --no-save --package-lock=false esbuild@0.28.2
NEXT_PUBLIC_MODE=MOCK npm run build
mv mock-out "mock-backup-$(date +%s)"
cp -R out mock-out
mkdir -p mock-out/design
cp mock-out/design.html mock-out/design/index.html
node scripts/preview.cjs
NEXT_PUBLIC_MODE=LIVE npm run build
cd ..
python3 scripts/aws_release.py package
```
