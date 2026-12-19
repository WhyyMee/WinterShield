# Delhi benchmark v1

**SIMULATED REPLAY · 18 December 2026.** Fictional shelters, donors, volunteers, routing assumptions, timestamps and weather. Planning only. No validated medical or emergency use. No live or historical observations were used.

## Reproduction

Run `python3.12 -m scripts.generate_scenarios --check` in the repository root to compare the three files byte for byte. Running the same command without `--check` deliberately rewrites the fixtures. The baseline never regenerates them. Preserve v1 when experimenting with alternate seeds.

[The generator](../scripts/generate_scenarios.py) uses Python 3.12's Random with independent string seeds formed from 20261218, a slash and a stream name. No score, route outcome or optimization result is used to choose a draw.

- The ten synthetic shelter coordinates span Delhi. One shelter has one request per scenario. Three origins have 175, 165 and 160 blankets or 65, 55 and 60 jackets. The two scenarios run independently.
- Fixed quantity lists sum to 700 blankets and 230 jackets. Each list is shuffled once using its own item/units stream. Report ages use item/arrival to sample ten distinct integer hours from 1 through 48 before 18:00 IST. All start with zero deliveries and zero commitments.
- The support stream draws an aggregate percentage from 20 through 85 for each zone. The capacity stream chooses 30, 35, 40, 45 or 50 slots for each volunteer, assigned to origins in round-robin order. Five volunteers serve each origin. The roster is shared between independent simulations.
- The weather stream draws each zone's minimum temperature from 2–10 °C and peak wind from 12–34 km/h. Fixed hourly offsets give twelve values covering 18:00–06:00 IST, with an exclusive end. The replay was simulated as fetched at 17:30 IST. Evaluate freshness at the frozen clock.
- Every origin–shelter pair stores the haversine distance rounded once to metres, using radius 6,371,008.8 m. A route is eligible at 17,000 m or less. This synthetic service radius creates overlapping catchments. It is not a road network.

## Scoring and review

[scoring.py](../backend/wintershield/scoring.py) takes a zone record, request rows and forecast plus an offset-aware planning timestamp. All point weights come from [score_weights.json](../config/score_weights.json). The five normalized values are individually bounded to [0,1] before multiplication. The denominator for unmet share sums all reported totals in the zone. Only confirmed units reduce outstanding need. When the last delivery is explicitly null, use the oldest outstanding report.

An incomplete series, missing input, misaligned window or fetch age over three hours gives HOLD with a null score and reasons. Exactly three hours is accepted. NO_NEED is excluded. A manual decision requires a score and nonblank note. It applies to one snapshot and preserves the warnings. An optional valid_until must be in the future. The coordinator API will require an expiry. Unknown demand cannot be repaired by changing priority.

For blanket zone Z01, the first report was at midnight on 17 December. At 18:00 on 18 December it has waited 42 hours. Cold contributes 30 × (15 − 7) / 15 = 16. Support contributes 25 × 0.20 = 5. Outstanding demand contributes 25 × 105 / 105 = 25. Wind contributes 10 × 29 / 40 = 7.25. Waiting contributes 10 × 42 / 48 = 8.75. Total priority is **62/100**.

## Allocation and comparison rules

1. Process requests by the actual instant of reporting, then demand ID. Ignore score magnitude in FCFS. Skip held requests and preserve existing deliveries and commitments.
2. For each request, visit eligible origins in ascending distance and ID order. Pick the smallest remaining carrier who fits the target, otherwise the largest remaining carrier. Break ties by volunteer ID. Split into whole-unit trips until no eligible supply remains.
3. Each trip consumes free stock, open demand and carrying slots. A volunteer may carry several bundles from one origin if their combined quantities fit. The capacity never resets within a run. A proposed carrier demonstrates feasibility and does not create a claim. Count each origin-to-shelter leg once. Exclude returns, road detours and travel to the origin.
4. Keep every plan tied to its full snapshot. Phase 3 must use the same matrix, remaining slots and demand bounds in [planning.py](../backend/wintershield/planning.py). Pass candidate trips to measure(snapshot, trips) before passing both metric records to compare(baseline, candidate). A different snapshot or infeasible trip is rejected.
5. High priority starts at an unrounded score of 70. Coverage divides newly proposed high-priority units by all requested units in those zones. Return N/A for a zero denominator. Held requests are unranked and count toward unmet units. Unmet equals requested minus confirmed, committed and newly proposed units. Positive coverage changes and negative unmet or distance changes improve their respective metrics. Every metric reports its own verdict. No composite winner is inferred.

The JSON reports include feasibility details beyond the Phase 0 API schema. The later API adapter must project these fields, translate HOLD to held and N/A to null, and keep planned trips separate from physical deliveries.
