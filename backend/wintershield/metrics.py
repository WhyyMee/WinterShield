"""Measure proposals in whole units and metres. Compare only matched snapshots."""

from .planning import Limits

HIGH_PRIORITY = 70
NA = "N/A"


def measure(snapshot, trips):
    limits = Limits(snapshot)
    high = {
        did
        for did, r in limits.requests.items()
        if (s := snapshot["scores"][r["zone_id"]]["score"]) is not None
        and s >= HIGH_PRIORITY
    }
    denominator = sum(limits.requests[k]["requested"] for k in high)
    planned = covered = distance = 0
    for trip in trips:
        limits.consume(trip)
        planned += trip["quantity"]
        distance += trip["distance_m"]
        if trip["demand_id"] in high:
            covered += trip["quantity"]
    return {
        "snapshot_id": snapshot["snapshot_id"],
        "item": limits.item,
        "requested": sum(r["requested"] for r in limits.requests.values()),
        "confirmed": sum(r["delivered"] for r in limits.requests.values()),
        "committed": sum(r["committed"] for r in limits.requests.values()),
        "planned": planned,
        "high_priority_requested": denominator,
        "high_priority_planned": covered,
        "high_priority_coverage": covered / denominator if denominator else NA,
        "unmet_units": sum(limits.need.values()),
        "distance_m": distance,
        "trip_count": len(trips),
        "held_demand_ids": sorted(k for k in limits.held if limits.need[k]),
        "unreachable_demand_ids": sorted(
            k for k in limits.requests if limits.need[k] and not limits.routes(k)
        ),
    }


def percentage_point_difference(baseline, candidate):
    if NA in (baseline, candidate):
        return NA
    return round(100 * (candidate - baseline), 10)


def compare(baseline, candidate):
    """Accept measure() outputs. A positive delta is candidate minus baseline."""
    for key in ("item", "snapshot_id", "requested", "high_priority_requested"):
        if baseline[key] != candidate[key]:
            raise ValueError("Different comparison inputs")
    deltas = {
        "coverage_pp": percentage_point_difference(
            baseline["high_priority_coverage"], candidate["high_priority_coverage"]
        ),
        "unmet_units": candidate["unmet_units"] - baseline["unmet_units"],
        "distance_m": candidate["distance_m"] - baseline["distance_m"],
    }
    report = {}
    for key, delta in deltas.items():
        if delta == NA:
            verdict = NA
        elif delta == 0:
            verdict = "TIE"
        elif (delta > 0) == (key == "coverage_pp"):
            verdict = "IMPROVEMENT"
        else:
            verdict = "REGRESSION"
        report[key] = {"delta": delta, "verdict": verdict}
    return report
