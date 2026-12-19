"""CP-SAT on one item. One slot per unit, one carrier per origin–shelter trip, multiple trips within that carrier's total slots.

An origin's carriers all serve the same routes. Units can split between trips,
so sum(free slots) at that origin is an exact projection of the trip constraints.
The deterministic decomposition below certifies a feasible carrier for every leg.
Priority uses nearest hundredth (decimal half-up). Distance uses the existing
haversine function's nearest whole metre, once per pair before multiplication.
"""

import math
from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal

from .metrics import measure
from .planning import Limits, validate_scenario

SEED = 20261218
PARTIAL = "PARTIAL, not proven optimal"
STAGES = (
    "minimum_coverage_bp",
    "priority_hundredths_units",
    "unit_metres",
    "rank_units",
)


def scaled(score):
    return int((Decimal(str(score)) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def _stage(model, expr, maximize, seconds, variables):
    from ortools.sat.python import cp_model as cp

    (model.maximize if maximize else model.minimize)(expr)
    solver = cp.CpSolver()
    solver.parameters.random_seed = SEED
    solver.parameters.num_workers = 1
    solver.parameters.max_time_in_seconds = seconds
    status = solver.solve(model)
    name = solver.status_name(status)
    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        return name, None, None
    return (
        name,
        int(solver.value(expr)),
        {key: int(solver.value(v)) for key, v in variables.items()},
    )


def _flows(snapshot, limits):
    from ortools.sat.python import cp_model as cp

    model = cp.CpModel()
    floor = model.new_int_var(0, 10000, "min_bp")
    pairs = {}
    costs = {}
    weight = {}
    by_shelter = {}
    for did, r in sorted(limits.requests.items()):
        if (
            did in limits.held
            or r["requested"] == r["delivered"]
            or not limits.routes(did)
        ):
            continue
        sid = r["shelter_id"]
        if sid in by_shelter:
            raise ValueError("Expected one demand per shelter and item")
        by_shelter[sid] = did
        score = snapshot["scores"][r["zone_id"]]
        if score["score"] is None or (
            score["status"] == "MANUAL" and not (score["reason"] or "").strip()
        ):
            raise ValueError("Unreviewed priority")
        weight[sid] = scaled(score["score"])
        incoming = []
        for distance, oid in limits.routes(did):
            x = model.new_int_var(
                0, min(limits.stock[oid], limits.need[did]), f"x_{oid}_{sid}"
            )
            pairs[oid, sid] = x
            costs[oid, sid] = distance
            incoming.append(x)
        model.add(sum(incoming) <= limits.need[did])
        model.add(
            (r["committed"] + sum(incoming)) * 10000
            >= floor * (r["requested"] - r["delivered"])
        )
    for oid, free in sorted(limits.stock.items()):
        outgoing = sum(x for (o, s), x in pairs.items() if o == oid)
        model.add(outgoing <= free)
        model.add(outgoing <= sum(limits.slots[v] for v in limits.carriers(oid)))
    keys = sorted(pairs)
    exprs = (
        floor,
        sum(weight[k[1]] * pairs[k] for k in keys),
        sum(costs[k] * pairs[k] for k in keys),
        sum(rank * pairs[k] for rank, k in enumerate(keys, 1)),
    )
    return model, exprs, pairs, by_shelter


def _pack(limits, flows, by_shelter):
    trips = []
    # Same best-fit rule as FCFS. Large bundles first per origin, stable ID ties.
    for (oid, sid), qty in sorted(
        flows.items(), key=lambda p: (p[0][0], -p[1], p[0][1])
    ):
        did = by_shelter[sid]
        while qty:

            def fit(vid, target=qty):
                slots = limits.slots[vid]
                return (0, slots, vid) if slots >= target else (1, -slots, vid)

            vid = min(limits.carriers(oid), key=fit)
            q = min(limits.slots[vid], qty)
            trip = {
                "origin_id": oid,
                "shelter_id": sid,
                "demand_id": did,
                "item": limits.item,
                "volunteer_id": vid,
                "quantity": q,
                "distance_m": limits.matrix[oid][sid]["straight_line_m"],
                "reason": "Proposed under coverage, priority, unit-distance and ID objectives",
            }
            limits.consume(trip)
            trips.append(trip)
            qty -= q
    return trips


def optimize(snapshot, *, seconds=2.0, last_approved=None):
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Per-stage time must be nonnegative and finite")
    validate_scenario(snapshot["scenario"])
    limits = Limits(snapshot)
    initial = limits.need.copy()
    held = [
        {
            "demand_id": k,
            "shelter_id": r["shelter_id"],
            "reason": snapshot["scores"][r["zone_id"]]["reason"],
        }
        for k, r in limits.requests.items()
        if snapshot["scores"][r["zone_id"]]["status"] == "HOLD"
    ]
    unreachable = [
        {"demand_id": k, "shelter_id": r["shelter_id"], "reason": "no route"}
        for k, r in limits.requests.items()
        if initial[k] and not limits.routes(k)
    ]
    stages = [{"name": n, "status": "NOT_RUN", "value": None} for n in STAGES]
    result = {
        "item": limits.item,
        "source": snapshot["forecast"].get("source"),
        "as_of": snapshot["scenario"]["as_of"],
        "simulated": snapshot["scenario"]["simulated"],
        "snapshot_id": snapshot["snapshot_id"],
        "method": "CP-SAT",
        "stages": stages,
        "held": held,
        "unreachable": unreachable,
        "retry": False,
        "kind": "PROPOSED",
    }
    if any(
        k not in limits.held and r["requested"] > r["delivered"] and limits.routes(k)
        for k, r in limits.requests.items()
    ):
        model, exprs, variables, shelters = _flows(snapshot, limits)
        flows = None
        result["status"] = "OPTIMAL"
        for i, expr in enumerate(exprs):
            status, value, allocation = _stage(model, expr, i < 2, seconds, variables)
            stages[i].update(status=status, value=value)
            if status not in ("OPTIMAL", "FEASIBLE"):
                if status == "UNKNOWN" and flows is not None:
                    result.update(status=PARTIAL, retry=True)
                    break
                return {
                    **result,
                    "kind": "UNCHANGED",
                    "status": status,
                    "retry": True,
                    "last_approved": deepcopy(last_approved),
                    "trips": [],
                }
            flows = allocation
            if status == "FEASIBLE":
                result.update(status=PARTIAL, retry=True)
                break
            if i < 3:
                model.add(expr >= value if i == 0 else expr == value)
        trips = _pack(limits, flows, shelters)
    else:
        result["status"] = "NO_ELIGIBLE_DEMAND"
        trips = []
    needs = []
    names = {
        "priority_hold": "held",
        "unreachable": "no route",
        "capacity": "volunteer capacity",
        "stock": "stock",
    }
    for did, r in sorted(limits.requests.items()):
        reasons = [names[x] for x in limits.blockers(did)]
        if limits.need[did] and not reasons:
            reasons = [
                "solver limit" if result["status"] == PARTIAL else "zero priority"
            ]
        needs.append(
            {
                **r,
                "proposed": initial[did] - limits.need[did],
                "remaining": limits.need[did],
                "constraints": reasons,
            }
        )
    return {
        **result,
        "needs": needs,
        "trips": trips,
        "metrics": measure(snapshot, trips),
        "remaining_stock": limits.stock,
        "remaining_capacity": limits.slots,
    }
