"""F10. Both algorithms receive independent decodes of one canonical byte string."""

import json
from hashlib import sha256

from .baseline import fcfs
from .metrics import NA, compare
from .optimizer import optimize
from .planning import Limits


def encode(snapshot):
    return json.dumps(
        snapshot, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def summarize(first, second):
    delta = compare(first["metrics"], second["metrics"])
    return {
        "fcfs": first["metrics"],
        "optimized": second["metrics"],
        "delta": delta,
        **{
            label: [k for k, row in delta.items() if row["verdict"] == verdict]
            for label, verdict in (
                ("IMPROVEMENTS", "IMPROVEMENT"),
                ("TIES", "TIE"),
                ("REGRESSIONS", "REGRESSION"),
                (NA, NA),
            )
        },
    }


def add_objectives(comparison, snapshot, first, second):
    """Compute realized coverage and unit-distance independently for each plan."""
    limits = Limits(snapshot)
    eligible = {
        k
        for k, r in limits.requests.items()
        if k not in limits.held and r["requested"] > r["delivered"] and limits.routes(k)
    }
    for name, plan in (("fcfs", first), ("optimized", second)):
        fields = comparison[name] = dict(plan["metrics"])
        fields["minimum_coverage_bp"] = min(
            (
                (r["proposed"] + r["committed"])
                * 10000
                // (r["requested"] - r["delivered"])
                for r in plan["needs"]
                if r["demand_id"] in eligible
            ),
            default=NA,
        )
        fields["unit_metres"] = sum(
            t["distance_m"] * t["quantity"] for t in plan["trips"]
        )
    for metric, sign in (("minimum_coverage_bp", 1), ("unit_metres", -1)):
        a, b = (comparison[method][metric] for method in ("fcfs", "optimized"))
        if NA in (a, b):
            delta = category = verdict = NA
        else:
            delta = b - a
            category, verdict = (
                ("TIES", "TIE")
                if delta == 0
                else ("IMPROVEMENTS", "IMPROVEMENT")
                if delta * sign > 0
                else ("REGRESSIONS", "REGRESSION")
            )
        comparison["delta"][metric] = {"delta": delta, "verdict": verdict}
        comparison[category].append(metric)


def compare_plans(snapshot, *, seconds=2.0, last_approved=None, solver=optimize):
    payload = encode(snapshot)
    digest = sha256(payload).hexdigest()
    first = fcfs(json.loads(payload))
    second = solver(json.loads(payload), seconds=seconds, last_approved=last_approved)
    if (
        first["snapshot_id"] != snapshot["snapshot_id"]
        or second["snapshot_id"] != first["snapshot_id"]
    ):
        raise ValueError("Planner used another snapshot")
    report = {
        "snapshot_id": snapshot["snapshot_id"],
        "input_sha256": digest,
        "item": snapshot["scenario"]["item"],
        "as_of": snapshot["scenario"]["as_of"],
        "simulated": snapshot["scenario"]["simulated"],
        "source": snapshot["forecast"].get("source"),
        "disclaimer": snapshot["scenario"]["notice"],
        "fcfs": first,
        "optimized": second,
        "comparison": None,
        "shelters": [],
        "S02": None,
    }
    if second["kind"] == "UNCHANGED":
        return report
    report["comparison"] = summarize(first, second)
    add_objectives(report["comparison"], snapshot, first, second)
    fcfs_by_id = {r["demand_id"]: r for r in first["needs"]}
    for r in second["needs"]:
        base = fcfs_by_id[r["demand_id"]]
        score = snapshot["scores"][r["zone_id"]]
        row = {
            "shelter_id": r["shelter_id"],
            "demand_id": r["demand_id"],
            "requested": r["requested"],
            "confirmed": r["delivered"],
            "committed": r["committed"],
            "priority": score["score"],
            "priority_status": score["status"],
            "fcfs_proposed": base["proposed"],
            "optimized_proposed": r["proposed"],
            "delta_units": r["proposed"] - base["proposed"],
            "fcfs_gap": base["remaining"],
            "optimized_gap": r["remaining"],
            "fcfs_reasons": base["constraints"],
            "optimized_reasons": r["constraints"],
        }
        report["shelters"].append(row)
        if r["shelter_id"] == "S02":
            report["S02"] = row
    return report
