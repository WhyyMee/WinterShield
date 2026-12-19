# WinterShield benchmark

SIMULATED REPLAY · 18 December 2026 · Proposed quantities only.

Python 3.12.14 · OR-Tools 9.15.6755 · 10 logical CPUs · macOS-27.2.1-arm64-arm-64bit

Shared interactive Mac, no idle isolation asserted. Warm imports. Includes ledger read, projection, FCFS, CP-SAT, packing and comparison. Excludes seed, writes and network.

One worker, seed 20261218, 2 s per stage. Times in seconds. P95 uses nearest rank.

| Item | Case | Runs | Median | P95 | Slowest | Target | Result | Proven |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| blanket | planning | 20 | 0.016165 | 0.016334 | 0.018248 | <3 | MET | 20/20 |
| blanket | reduction | 20 | 0.015599 | 0.015814 | 0.015905 | <5 | MET | 20/20 |
| blanket | cancellation | 20 | 0.017392 | 0.017742 | 0.017799 | <5 | MET | 20/20 |
| jacket | planning | 20 | 0.011647 | 0.011904 | 0.012024 | <3 | MET | 20/20 |
| jacket | reduction | 20 | 0.016132 | 0.016488 | 0.024299 | <5 | MET | 20/20 |
| jacket | cancellation | 20 | 0.010164 | 0.010409 | 0.010497 | <5 | MET | 20/20 |

## Blanket

| Metric | FCFS | CP-SAT | Change | Verdict |
| --- | ---: | ---: | ---: | --- |
| high_priority_coverage | 77.0833% | 71.2500% | -5.8333333333 | REGRESSION |
| unmet_units | 200 | 200 | 0 | TIE |
| distance_m | 97764 | 107751 | 9987 | REGRESSION |
| minimum_coverage_bp | 0 | 7066 | 7066 | IMPROVEMENT |
| unit_metres | 3262475 | 3027218 | -235257 | IMPROVEMENT |

S02 priority 70.67. Proposed 0 → 39 of 55. Coverage changes are percentage points.

## Jacket

| Metric | FCFS | CP-SAT | Change | Verdict |
| --- | ---: | ---: | ---: | --- |
| high_priority_coverage | 100.0000% | 77.2727% | -22.7272727273 | REGRESSION |
| unmet_units | 50 | 50 | 0 | TIE |
| distance_m | 82900 | 88699 | 5799 | REGRESSION |
| minimum_coverage_bp | 0 | 7619 | 7619 | IMPROVEMENT |
| unit_metres | 1192989 | 1093974 | -99015 | IMPROVEMENT |

S02 priority 69.83. Proposed 10 → 16 of 20. Coverage changes are percentage points.
