# Reviewing the field manual

Open WinterShield-Field-Manual.html in a browser. It embeds the components, fonts and recorded data. The offline preview needs no server. The complete source lives in frontend/app/design. The existing operations screen is unchanged.

## Run locally

From the extracted wintershield directory, use the prebuilt version.

    python3.12 -m http.server 3100 --bind 127.0.0.1 --directory frontend/mock-out

Open http://127.0.0.1:3100/design/ in a browser. The mock export includes an embedded offline copy under design/index.html.

For the Next.js source, run the following from wintershield/frontend and open http://127.0.0.1:3000/design.

    npm ci
    npm run check
    npm run dev

For a fresh static export with the local demo host, run the following from wintershield.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m pytest -q
    (cd frontend && npm ci && NEXT_PUBLIC_MODE=LIVE npm run build)
    python -m scripts.web_demo

Open http://127.0.0.1:8000/design. The host adds the two static route spellings /design and /design/ without issuing login tokens on either route. The manual uses recorded data in both modes.

In a second terminal at wintershield/frontend, with local Chrome installed, run the regression suite for this route.

    npm test -- tests/design.spec.ts

The suite saves screenshots under test-results, checks both shifts, exercises seven state settings and asks Chrome for 4× CPU slowdown. It requires a local Chrome process that can start. It does not measure a guaranteed frame rate.

## Scope and data

- Use the masthead selector to inspect default, hover, focus, disabled, loading, error and reduced-motion examples across the eight interactive chapters. Foundations contains the static tokens. The operating system's reduced-motion preference wins.
- The opening stock comes from the frozen reduction exercise. The four stations sum to 500 blankets or 180 jackets. Bundles are symbolic stacks, capped at four. Read the quantity below each station for exact inventory.
- The receipt is an excerpt of nine real in-memory ledger events. Restart rewinds only the specimen. The register, route schematic, allocation and V01 ticket use the separate planning snapshot. Routes are direct coordinate pairs. The schematic is a component study, with the geographic screen reserved for the next checkpoint.
- The ticket and claim conflict are local interaction studies. V01 and V04 have matching capacities and the same origin. The example assigns V01 the win. No API requests are sent. Error mode demonstrates failure messages, including an expired forecast. It does not change any source record.
- From wintershield, python -m scripts.record_design refreshes frontend/app/design/capture.json using the project environment. It reads the reduction service events and times the four CP-SAT stages in memory. The recorded result is checked against each frozen optimized plan. The stamps show those individual elapsed times at reading speed. They are machine-dependent samples. No benchmark targets were rerun or changed.
- Font licenses are under frontend/app/design/fonts. The skyline and bundle art are in graphics.tsx.

## Verification for this revision

Strict TypeScript and the production build succeeded. The Python suite printed 196 passed, 1 warning in 13.49s. FastAPI imports a deprecated OpenTelemetry module.

The in-app browser's Playwright controls and screenshots were used at 360, 768 and 1440 CSS pixels. The first pass showed an undersized title, a phone index pushing the stepper too far down, and 20 accessible names missing visible text. The corrected version restores the display scale, uses a phone chapter selector and preserves the IDs in accessible names. The night palette uses light steel and pale signal ink. There are no glass surfaces, feature-card grids, gradient type or ambient loops.

Axe 4.14.0 tested the default component state with WCAG A and AA tags through WCAG 2.2. For each row below the Next export and the standalone HTML both returned the same result.

| Width | Shift | Document width | Violations | Incomplete |
| --- | --- | --- | --- | --- |
| 360 | Day | 360 | 0 | 0 |
| 360 | Night | 360 | 0 | 0 |
| 768 | Day | 768 | 0 | 0 |
| 768 | Night | 768 | 0 | 0 |
| 1440 | Day | 1440 | 0 | 0 |
| 1440 | Night | 1440 | 0 | 0 |

Automated results cover the default state. They do not establish complete WCAG compliance. The independent Chrome runner exited with SIGABRT before the test body. Its run reported 1 failed and 2 did not run. CPU throttling, frame rate, Lighthouse and exhaustive assistive technology checks remain unverified. The existing Phase 4 logs concern the earlier operations UI.
