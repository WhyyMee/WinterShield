# WinterShield benchmark

SIMULATED REPLAY · 18 December 2026 · Proposed quantities only.

Python 3.12.16 · OR-Tools 9.15.6755 · 9 logical CPUs · Linux-6.18.64-x86_64-with-glibc2.41

Shared execution environment. Other release checks may be running. Warm imports. Includes ledger read, projection, FCFS, CP-SAT, packing and comparison. Excludes seed, writes and network.

One worker, seed 20261218, 2 s per stage. Times in seconds. P95 uses nearest rank.

| Item | Case | Runs | Median | P95 | Slowest | Target | Result | Proven |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| blanket | planning | 20 | 0.063313 | 0.071414 | 0.071990 | <3 | MET | 20/20 |
| blanket | reduction | 20 | 0.072866 | 0.086811 | 0.138988 | <5 | MET | 20/20 |
| blanket | cancellation | 20 | 0.062313 | 0.115306 | 0.165005 | <5 | MET | 20/20 |
| jacket | planning | 20 | 0.064952 | 0.087352 | 0.102346 | <3 | MET | 20/20 |
| jacket | reduction | 20 | 0.047041 | 0.100048 | 0.129091 | <5 | MET | 20/20 |
| jacket | cancellation | 20 | 0.042533 | 0.048304 | 0.098477 | <5 | MET | 20/20 |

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
