"""Time 20 fresh comparisons per case and item. Exclude fixture construction and disk writes."""

import argparse
import json
import math
import os
import platform
import statistics
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from backend.wintershield.compare import encode
from backend.wintershield.optimizer import SEED
from backend.wintershield.planning import FILES, ROOT, fingerprint
from backend.wintershield.replanning import evaluate
from scripts.replan_cases import COORD, scenario

CASES = {"planning": 3, "reduction": 5, "cancellation": 5}


def summarize(samples, target):
    median = statistics.median(samples)
    return {
        "runs": len(samples),
        "median": median,
        "p95": sorted(samples)[math.ceil(0.95 * len(samples)) - 1]
        if len(samples) >= 20
        else None,
        "slowest": max(samples),
        "target": target,
        "verdict": "MET" if median < target else "MISSED",
        "seconds": samples,
    }


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        + "\n",
        encoding="utf-8",
    )


def save_bundle(folder, snapshot, report):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "snapshot.json").write_bytes(encode(snapshot))
    for key in ("fcfs", "optimized"):
        write(folder / (key + ".json"), report[key])
    write(
        folder / "comparison.json",
        {k: v for k, v in report.items() if k not in ("fcfs", "optimized")},
    )


def benchmark(out, seconds=2.0):
    import ortools
    from ortools.sat.python import cp_model  # noqa: F401

    meta = {
        "python": platform.python_version(),
        "ortools": ortools.__version__,
        "platform": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "workers": 1,
        "seed": SEED,
        "per_stage_s": seconds,
        "idle": False,
        "idle_note": "Shared execution environment. Other release checks may be running.",
        "started_utc": datetime.now(UTC).isoformat(),
        "load_average_start": os.getloadavg() if hasattr(os, "getloadavg") else None,
        "scope": "Warm imports. Includes ledger read, projection, FCFS, CP-SAT, packing and comparison. Excludes seed, writes and network.",
        "p95_method": "nearest rank, observation 19 of 20",
    }
    data = {"environment": meta, "timings": []}
    lines = [
        "# WinterShield benchmark",
        "",
        "SIMULATED REPLAY · 18 December 2026 · Proposed quantities only.",
        "",
        f"Python {meta['python']} · OR-Tools {meta['ortools']} · {meta['logical_cpus']} logical CPUs · {meta['platform']}",
        "",
        meta["idle_note"] + " " + meta["scope"],
        "",
        f"One worker, seed {SEED}, {seconds:g} s per stage. Times in seconds. P95 uses nearest rank.",
        "",
        "| Item | Case | Runs | Median | P95 | Slowest | Target | Result | Proven |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    print(
        f"Python {meta['python']} | OR-Tools {meta['ortools']} | CPUs {meta['logical_cpus']} | idle: no | workers 1 | seed {SEED}"
    )
    print("item case n median_s p95_s slowest_s target_s result optimal")
    comparison = []
    for item in FILES:
        for case, target in CASES.items():
            svc = scenario(item, case)
            baseline = svc.repo.audited_snapshot()
            durations = []
            statuses = Counter()
            hashes = set()
            for _ in range(20):
                start = time.perf_counter_ns()
                snap, report = evaluate(svc, COORD, item, seconds=seconds)
                durations.append((time.perf_counter_ns() - start) / 1e9)
                statuses[report["optimized"]["status"]] += 1
                hashes.add(fingerprint(report))
            if (
                svc.repo.audited_snapshot() != baseline
                or not svc.reconcile(COORD)["ok"]
            ):
                raise RuntimeError("Benchmark mutated the ledger")
            stats = summarize(durations, target)
            if statuses["OPTIMAL"] != 20 or len(hashes) != 1:
                stats["verdict"] = "INCOMPLETE"
            data["timings"].append(
                {
                    **stats,
                    "item": item,
                    "case": case,
                    "statuses": dict(statuses),
                    "unique_outputs": len(hashes),
                    "input_sha256": report["input_sha256"],
                }
            )
            save_bundle(out / "phase3" / item / case, snap, report)
            timing = [f"{stats[k]:.6f}" for k in ("median", "p95", "slowest")]
            fields = [
                item,
                case,
                "20",
                *timing,
                f"<{target}",
                stats["verdict"],
                f"{statuses['OPTIMAL']}/20",
            ]
            print(*fields)
            lines.append("| " + " | ".join(fields) + " |")
            if case == "planning" and report["comparison"]:
                m = report["comparison"]
                comparison.append(
                    f"\n## {item.title()}\n\n| Metric | FCFS | CP-SAT | Change | Verdict |\n| --- | ---: | ---: | ---: | --- |"
                )
                for key, delta in [
                    ("high_priority_coverage", "coverage_pp"),
                    ("unmet_units", "unmet_units"),
                    ("distance_m", "distance_m"),
                    ("minimum_coverage_bp", "minimum_coverage_bp"),
                    ("unit_metres", "unit_metres"),
                ]:
                    pair = [m[method][key] for method in ("fcfs", "optimized")]
                    if delta == "coverage_pp":
                        pair = [
                            f"{n:.4%}" if isinstance(n, (float, int)) else n
                            for n in pair
                        ]
                    row = m["delta"][delta]
                    comparison.append(
                        f"| {key} | {pair[0]} | {pair[1]} | {row['delta']} | {row['verdict']} |"
                    )
                s = report["S02"]
                comparison.append(
                    f"\nS02 priority {s['priority']:.2f}. Proposed {s['fcfs_proposed']} → {s['optimized_proposed']} of {s['requested']}. Coverage changes are percentage points."
                )
    write(out / "benchmark.json", data)
    (out / "benchmark.md").write_text(
        "\n".join(lines + comparison) + "\n", encoding="utf-8"
    )
    if any(t["verdict"] == "INCOMPLETE" for t in data["timings"]):
        raise SystemExit("Incomplete run. Inspect status counts and output hashes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--stage-seconds", type=float, default=2)
    args = parser.parse_args()
    benchmark(args.output, args.stage_seconds)
