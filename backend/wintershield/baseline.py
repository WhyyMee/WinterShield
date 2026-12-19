"""Run the deterministic WinterShield first-come-first-served benchmark."""

import argparse
import json
from pathlib import Path

from .metrics import NA, measure
from .planning import FILES, ROOT, Limits, load_snapshot
from .scoring import instant


def fcfs(snapshot):
    limits = Limits(snapshot)
    trips = []
    needs = []
    ordered = sorted(
        limits.requests.values(),
        key=lambda r: (instant(r["reported_at"]), r["demand_id"]),
    )
    for row in ordered:
        did = row["demand_id"]
        before = limits.need[did]
        if did not in limits.held:
            for distance, oid in limits.routes(did):
                while limits.need[did] and limits.stock[oid]:
                    carriers = limits.carriers(oid)
                    if not carriers:
                        break
                    target = min(limits.need[did], limits.stock[oid])

                    # Use the smallest sufficient carrier, otherwise the largest available.
                    def fit(vid, target=target):
                        slots = limits.slots[vid]
                        return (0, slots, vid) if slots >= target else (1, -slots, vid)

                    vid = min(carriers, key=fit)
                    trip = {
                        "origin_id": oid,
                        "demand_id": did,
                        "shelter_id": row["shelter_id"],
                        "volunteer_id": vid,
                        "quantity": min(target, limits.slots[vid]),
                        "item": limits.item,
                        "distance_m": distance,
                        "reason": "FCFS by report time, nearest feasible origin",
                    }
                    limits.consume(trip)
                    trips.append(trip)
        needs.append(
            {
                **row,
                "proposed": before - limits.need[did],
                "remaining": limits.need[did],
                "constraints": limits.blockers(did),
            }
        )
    return {
        "method": "FCFS",
        "source": snapshot["forecast"].get("source"),
        "as_of": snapshot["scenario"]["as_of"],
        "simulated": snapshot["scenario"]["simulated"],
        "snapshot_id": snapshot["snapshot_id"],
        "trips": trips,
        "needs": needs,
        "remaining_stock": limits.stock,
        "remaining_capacity": limits.slots,
        "metrics": measure(snapshot, trips),
    }


def save(directory, item):
    snapshot = load_snapshot(item)
    outcome = fcfs(snapshot)
    directory.mkdir(parents=True, exist_ok=True)
    for suffix, value in (("snapshot", snapshot), ("fcfs", outcome)):
        (directory / f"{item}_{suffix}.json").write_text(
            json.dumps(
                value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
            )
            + "\n",
            encoding="utf-8",
        )
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", choices=[*FILES, "both"], default="both")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    previous = None
    for item in FILES if args.item == "both" else [args.item]:
        result = save(args.output, item)
        source = result["source"] or "FORECAST UNAVAILABLE"
        label = f"{source} | {result['as_of'][:10]} | FCFS proposals only"
        if label != previous:
            print(label)
            previous = label
        m = result["metrics"]
        if m["held_demand_ids"]:
            print("HOLD:", ", ".join(m["held_demand_ids"]))
        ratio = m["high_priority_coverage"]
        coverage = NA if ratio == NA else f"{ratio:.2%}"
        print(
            f"{item}: planned {m['planned']}/{m['requested']} | unmet {m['unmet_units']} | "
            f"high priority {m['high_priority_planned']}/{m['high_priority_requested']} ({coverage}) | "
            f"{m['trip_count']} trips | {m['distance_m'] / 1000:.3f} km"
        )


if __name__ == "__main__":
    main()
