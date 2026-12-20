> **Historical interface notes.** Use the [current README](../README.md) for source checkout, deployment and test instructions. Current cloud sign-in and request routing supersede the earlier limitations below.

# WinterShield · Delhi relief interface

## Run locally

The archive includes a prebuilt LIVE export under frontend/out and a frozen static export under frontend/mock-out. The launcher serves the LIVE app on loopback. From wintershield with Python 3.12 installed, run the following.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m scripts.web_demo

Open http://127.0.0.1:8000/ in Chrome. Do not expose this development server to the network. A local page contains three short-lived signed development tokens for the role switcher. Use a single server worker. Reload after one hour to obtain a fresh token. Refreshing the browser returns to the initial selection. Each reset chooses a fresh in-memory UUID. It never deletes a prior ledger. Restart to clear memory after 64 run selections.

To use the frozen export without Python packages or AWS, serve it from wintershield.

    python3.12 -m http.server 3000 --bind 127.0.0.1 --directory frontend/mock-out

Open http://127.0.0.1:3000/ in Chrome. Use localhost or loopback for secure context APIs. Opening exported HTML directly from disk will not resolve Next static assets.

## Rebuild and verify

Use Node 22.16 or newer with npm and Chrome. The tested environment used Node 26.3.0. From wintershield, activate the Python environment above and run these commands.

    python -m pytest -q
    cd frontend
    npm ci
    npm run generate
    npm run check
    npm run test:components
    NEXT_PUBLIC_MODE=MOCK npm run build
    NEXT_PUBLIC_MODE=LIVE npm run build
    cd ..
    python -m scripts.web_demo

NEXT_PUBLIC_MODE is the sole build-time selector. The default is MOCK. Each build replaces frontend/out. To run a frozen development server, use NEXT_PUBLIC_MODE=MOCK npm run dev from frontend. The LIVE build expects scripts.web_demo at the same origin. The basic Phase 2 launcher lacks the opt-in board and review implementation.

Stop any process on port 8000 before the complete browser suite. Use the following commands from wintershield with the Python environment active.

    bash scripts/verify_ui.sh
    bash scripts/smoke_lambda_container.sh

The verification script builds both modes, starts and stops its own loopback server, runs Playwright with Chrome, records screenshots in frontend/captures, runs axe-core for seven views in both themes, and saves dashboard Lighthouse reports. LIVE alone covers a genuine stale approval. The map tests block remote tile requests or use deterministic blank tiles. The motion sample measures requestAnimationFrame frequency and renderer main-thread task time over a short interval. It cannot certify frame pacing on other devices or isolate compositor and GPU costs. The smoke image defaults to linux/arm64. Set LAMBDA_PLATFORM=linux/amd64 for x86.

## Files in implementation order

1. app/globals.css, app/layout.tsx, app/page.tsx, app/fonts, components/ui/button.tsx, components/ui/sheet.tsx, components/sky.tsx, components/workspace.tsx, components/common.tsx, scripts/generate.mjs, lib/generated.ts and lib/api.ts implement the visual system, source-built shadcn-style primitives, role switcher, strict client and replay adapter. The fonts are local with OFL notices. The generator consumes docs/openapi.json from the repository and supports the schema subset in this contract. The backend declares flexible comparison dictionaries, so lib/api.ts narrows those known result shapes using the original result files.
2. components/dashboard.tsx contains inventory, forms, outstanding requests, reconciliation, priority segments and held zones. The ten seeded shelters all have existing demand. Selecting a known shelter with no record uses version zero. Adding new geographical locations needs separate support.
3. components/atlas.tsx renders Leaflet, ten zone markers positioned at simulated shelters, three origins, straight-line proposals, temperatures and the same keyboard list when tiles fail. The input contains points without zone polygons. Geographical labels use the frozen Delhi catalog. The board provides the current needs, priority and distance matrix.
4. components/optimizer.tsx renders stage results, draft approval, fallback, F10 metrics, the S02 counter and the Recharts comparison. Phase 3 returns stage statuses together. All four remain pending until the request returns. Check the input version on any older proposal.
5. components/volunteer.tsx implements claim, release, pickup, full handoff, return and capacity feedback. Volunteer 1 is V01. Volunteer 2 is V04. Both belong to O1 and can contest the same load. V02 belongs to O2.
6. components/replan.tsx separates affected loads, proposed redirects, physical receipt and completed deliveries. Confirm each split using the refreshed child ID and current destination version. Approving a separate new-stock draft does not approve a redirect.
7. backend/wintershield/weather.py and web.py implement server-side Open-Meteo and manual review in the repository root. Held zones → New run with Open-Meteo explicitly selects a separate weather run. The live service records one 12-hour window per run with source and fetch time. It checks freshness on each read. If a location fails or becomes stale, its score remains null and forecast readings use the labeled replay for reference. A manual decision requires a reason and expiration. Start a new replay run to rank the entire frozen dataset again. The scenario clock stays fixed for the labeled replay. The board refreshes every 30 seconds in LIVE.
8. components/demo.tsx, tests/dispatch.spec.ts, tests/components.cjs, scripts/audit.mjs and the top-level tests/test_web_demo.py, scripts/verify_ui.sh, scripts/web_demo.py and scripts/smoke_lambda_container.sh implement the guided demonstration and checks.

## API capabilities and gaps

No additional business operation paths were introduced. The normal API keeps its original 501 behavior when no board or review provider is configured. The local demo implements GET /v1/board and POST /v1/zones/review using their existing schemas. Reviews create versioned, idempotent ledger events. The optimizer gets the reviewed snapshot via an optional service projection. X-Demo-Run, X-Demo-Item and X-Demo-Weather select demo state outside the production API contract.

Missing capabilities are a production sign-in and refresh flow, an authenticated persistent demo reset, a solver progress stream, a separate forecast refresh/history operation, volunteer profile and assignment-directory queries, arbitrary shelter creation and real road routing. POST /v1/zones/vulnerability is still a stub. The local token adapter must be replaced with a real Cognito token provider and verifier before deployment. The development role selector is intentionally unsuitable for production.

MOCK uses frozen JSON under results/phase3. Preview replays the saved proposal. Approval, task transitions and the claim conflict are session-local demonstrations. Editing supply, saving free-form demand, saving a score and resolving a destination require LIVE. After approval the original FCFS comparison remains a historical replay. Use LIVE for updated or audited calculations. The two item runs have independent inventories and rosters.

## Recording checklist · 2 minutes 50 seconds

| Time | Capture |
| --- | --- |
| 0:00–0:20 | LIVE badge, Delhi skyline, 500 available and 700 requested, replay label |
| 0:20–0:40 | Ten zones, S02 temperature, contribution detail, straight-line route disclaimer |
| 0:40–1:10 | Generate and review the four proven stages. Highlight S02 from 0 to 39, coverage floor and the high-priority and trip distance regressions |
| 1:10–1:30 | Approve, view reserved inventory and switch to a volunteer at 360 px |
| 1:30–1:55 | Demo · start a separate run, compare, approve and race. Capture the winner and current-task 409 |
| 1:55–2:20 | Confirm pickup, reduce the request and review the ten-unit surplus |
| 2:20–2:40 | Reconcile the ledger. Show retained and returned stock using the two Walkthrough branches |
| 2:40–2:50 | Close with the source, audit trail and safety disclaimer |

Planning aid only. Not validated for medical or emergency use. All shelters, volunteers and demand are simulated.

