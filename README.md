# WinterShield · Phase 4

[Run instructions, ordered file guide, API gaps and 2:50 recording checklist](frontend/README.md) · [Previous solver and benchmark notes](docs/phase3.md) · [OpenAPI](docs/openapi.json)

## Fast start on macOS

The archive includes both compiled web builds. Run these commands from the extracted wintershield folder for the signed local demo.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m scripts.web_demo

Open http://127.0.0.1:8000/ and choose Demo → Run demo. To record one action at a time select Reset scenario, then each enabled step in order. LIVE indicates a real local FastAPI ledger. Weather defaults to SIMULATED REPLAY, 18 Dec 2026. This server issues short-lived demo tokens to the page. Keep it bound to loopback.

For the frozen client alone, no package installation is required.

    python3.12 -m http.server 3000 --bind 127.0.0.1 --directory frontend/mock-out

Open http://127.0.0.1:3000/. Use the LIVE build for auditable writes.

## Evidence

The final browser log in results/phase4/browser.log includes both production builds and their browser checks. The API test log is pytest.log. See results/phase4 for component tests, both dashboard Lighthouse reports and the Docker engine result. The Playwright suite generates screenshots locally under frontend/captures. The map accessibility checks cover the list fallback, with separate functional checks for keyboard-enabled markers on deterministic tiles. A skipped MOCK case is a live-only 409 check. Both locations are fictional test fixtures.

Browser testing initially exposed a reset that discarded the current demo step and an accessible-name mismatch on the numbered controls. Both were fixed, the app-level alert assertions were scoped to avoid matching Next's route announcer, and both builds were retested. The local Docker daemon was inaccessible. No claim is made about Lambda, AWS authentication, DynamoDB, external weather availability or real road routing.

The frozen data, weights, optimizer, baseline, benchmark inputs and Phase 3 results are unchanged. In the existing backend only api.py and replanning.py changed to dispatch the configured board and manual review and to accept the service's projected snapshot. The default service retains its original contract.

Planning aid only. Not validated for medical or emergency use. All shelters, volunteers and demand are simulated.
