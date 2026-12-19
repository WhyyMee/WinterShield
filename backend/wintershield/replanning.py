"""Project a consistent Phase 2 ledger into one Phase 1 planning snapshot."""

from copy import deepcopy
from datetime import UTC
from functools import lru_cache

from .compare import compare_plans
from .dispatch import COORD
from .planning import load_snapshot, make_snapshot
from .service import authorize, demand_id, group, require
from .state import occupied, stock_id, verify


def reserve_open(slots, counts):
    """Pack previously opened indivisible tasks before proposing new split trips."""
    loads = sorted(counts, reverse=True)

    @lru_cache(None)
    def assign(i, left):
        if i == len(loads):
            return left
        seen = set()
        for j in sorted(range(len(left)), key=lambda j: (left[j], j)):
            if left[j] in seen or left[j] < loads[i]:
                continue
            seen.add(left[j])
            result = assign(i + 1, left[:j] + (left[j] - loads[i],) + left[j + 1 :])
            if result is not None:
                return result
        return None

    result = assign(0, tuple(slots))
    require(result is not None, "Existing open tasks cannot fit remaining carriers")
    return result


def project(rows, item, *, clock=None):
    verify(rows)
    frozen = load_snapshot(item)
    d = deepcopy(frozen["scenario"])
    if clock is not None:
        d["as_of"]=clock
    config = rows.get("CONFIG")
    require(config is not None, "Initialize the Delhi scenario first")
    requests = {r["shelter_id"]: r for r in group(rows, "D") if r["item"] == item}
    points = {p["origin_id"] for p in d["collection_points"]}
    require(
        requests and set(requests) <= {r["shelter_id"] for r in d["requests"]},
        "No matching Delhi demand or unknown location",
    )
    require(
        all(s["origin_id"] in points for s in group(rows, "S") if s["item"] == item),
        "Unknown collection point",
    )
    for p in d["collection_points"]:
        p["available"] = rows.get(stock_id(p["origin_id"], item), {}).get(
            "available", 0
        )
    d["requests"] = [r for r in d["requests"] if r["shelter_id"] in requests]
    for r in d["requests"]:
        current = requests[r["shelter_id"]]
        require(current["zone_id"] == r["zone_id"], "Incorrect Delhi zone")
        for key in ("requested", "delivered", "committed", "reported_at"):
            r[key] = current[key]
        if current["delivered"]:
            # Service demo actions occur at the fixed logical replay instant.
            next(z for z in d["zones"] if z["zone_id"] == r["zone_id"])[
                "last_delivery_at"
            ] = d["as_of"]
    tasks = group(rows, "T")
    volunteers = []
    for vid, v in sorted(config["volunteers"].items()):
        require(v["origin_id"] in points, "An origin is required for every carrier")
        volunteers.append(
            {
                "volunteer_id": vid,
                "origin_id": v["origin_id"],
                "capacity": v["capacity"],
                "occupied": occupied(rows, vid),
            }
        )
    for oid in sorted(points):
        carriers = [v for v in volunteers if v["origin_id"] == oid]
        counts = [
            t["quantity"]
            for t in tasks
            if t["origin_id"] == oid
            and t["owner_id"] is None
            and t["status"] in ("OPEN", "NEEDS_REVIEW")
        ]
        remaining = reserve_open(
            [v["capacity"] - v["occupied"] for v in carriers], counts
        )
        for v, left in zip(carriers, remaining, strict=True):
            v["occupied"] = v["capacity"] - left
        if config["routes"] is not None:
            for sid, route in d["reachability"][oid].items():
                route["reachable"] &= sid in config["routes"].get(oid, [])
    d["volunteers"] = volunteers
    return make_snapshot(d, frozen["forecast"], frozen["weights"], frozen["overrides"])


def affected(rows, item, report, matrix):
    """Pending custody is separate from free-stock optimization. No stock writes."""
    residual = {s["shelter_id"]: s["optimized_gap"] for s in report["shelters"]}
    ordered = sorted(
        report["shelters"], key=lambda s: (-(s["priority"] or 0), s["shelter_id"])
    )
    proposals = []
    for t in group(rows, "T"):
        if t["item"] != item or t["status"] != "NEEDS_REVIEW":
            continue
        surplus = t["quantity"] - t["committed"]
        actions = []
        if t["committed"]:
            actions.append(
                {
                    "approve": "reconfirm",
                    "quantity": t["committed"],
                    "demand_id": t["demand_id"],
                    "destination_version": rows["D#" + t["demand_id"]]["version"],
                }
            )
        if surplus:
            routes = matrix[t["origin_id"]]
            for dest in ordered:
                sid = dest["shelter_id"]
                if (
                    dest["priority"] is None
                    or not residual[sid]
                    or not routes[sid]["reachable"]
                ):
                    continue
                q = min(residual[sid], surplus)
                did = demand_id(sid, item)
                actions.append(
                    {
                        "approve": "redirect",
                        "demand_id": did,
                        "quantity": q,
                        "destination_version": rows["D#" + did]["version"],
                    }
                )
                surplus -= q
                residual[sid] -= q
                if not surplus:
                    break
        if surplus:
            actions.append(
                {"approve": "return", "quantity": surplus, "origin_id": t["origin_id"]}
            )
        proposals.append(
            {
                "task_id": t["task_id"],
                "expected_version": t["version"],
                "quantity": t["quantity"],
                "surplus": t["quantity"] - t["committed"],
                "actions": actions,
                "requires_approval": True,
            }
        )
    return proposals


def evaluate(service, actor, item, *, expected=None, seconds=2.0):
    authorize(actor, COORD)
    seq, rows, events = service.repo.audited_snapshot()
    require(expected is None or seq == expected, "Snapshot changed", {"sequence": seq})
    current = getattr(service,"snapshot_for", project)(rows, item)
    previous = next(
        (
            e["changes"][e["target"]]
            for e in reversed(events)
            if e["action"] == "plans/approve"
            and any(
                t.get("item") == item
                for k, t in e["changes"].items()
                if k.startswith("T#")
            )
        ),
        None,
    )
    report = compare_plans(current, seconds=seconds, last_approved=previous)
    report["sequence"] = seq
    report["affected"] = (
        affected(rows, item, report, current["scenario"]["reachability"])
        if report["comparison"]
        else []
    )
    report["locked_tasks"] = [
        t
        for t in group(rows, "T")
        if t["item"] == item
        and t["status"] not in ("VOIDED", "RETURNED", "NEEDS_REVIEW")
    ]
    report["reopened"] = [
        {"task_id": e["task_id"], "quantity": e["quantity"]}
        for e in events
        if e["action"] == "tasks/release"
        and rows[e["target"]]["item"] == item
        and rows[e["target"]]["status"] == "OPEN"
        and rows[e["target"]]["version"] == e["new_version"]
    ]
    report["voided"] = [
        t for t in group(rows, "T") if t["item"] == item and t["status"] == "VOIDED"
    ]
    return current, report


def preview(service, actor, command, *, seconds=2.0):
    """Compute without a write lock, then atomically save only a version-fenced draft."""
    from datetime import datetime

    from .dispatch import Dispatch, Draft, Entry
    from .repository import Commit
    from .service import digest, plan

    authorize(actor, COORD)
    rid = str(command.request_id)
    signature = digest(
        [actor.model_dump(), "plans/preview", command.model_dump(mode="json")]
    )

    def unwrap(receipt):
        require(
            receipt["fingerprint"] == signature,
            "Request ID reused with different input",
        )
        return receipt["response"]

    cached = service.repo.receipt(rid)
    if cached:
        return unwrap(cached)
    try:
        _, report = evaluate(
            service,
            actor,
            command.item,
            expected=command.expected_version,
            seconds=seconds,
        )
    except Exception:
        # An identical concurrent preview may already have advanced the sequence.
        cached = service.repo.receipt(rid)
        if cached:
            return unwrap(cached)
        raise
    report["draft"] = None
    result = report["optimized"]
    if result["kind"] == "UNCHANGED" or not result["trips"]:
        return report
    lines = [
        {
            "origin_id": t["origin_id"],
            "demand_id": demand_id(t["shelter_id"], t["item"]),
            "quantity": t["quantity"],
        }
        for t in result["trips"]
    ]
    require(len(lines) <= 90, "Too many trips for the Phase 2 draft")
    draft = Draft(
        request_id=rid,
        expected_version=0,
        reason=command.reason,
        plan_id="opt-" + rid,
        lines=lines,
    )

    def save(tx):
        require(
            tx.sequence == report["sequence"],
            "Snapshot changed",
            {"sequence": tx.sequence},
        )
        rows = tx.view()
        key, total = plan(rows, draft, "draft", tx.sequence)
        tx.put(key, rows[key], 0)
        verify(tx.view())
        report["draft"] = Dispatch.model_validate(tx.get(key)).model_dump(mode="json")
        event = Entry(
            actor=actor.user_id,
            role=actor.role,
            timestamp=datetime.now(UTC),
            reason=command.reason,
            quantity=total,
            prior_version=0,
            new_version=1,
            request_id=rid,
            task_id=None,
            sequence=tx.sequence + 1,
            action="plans/preview",
            target=key,
            changes=tx.pending,
        )
        return Commit(event.model_dump(mode="json"), report, signature)

    return unwrap(service.repo.transaction(rid, save))
