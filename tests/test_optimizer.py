import hashlib
import itertools
import json
from copy import deepcopy

import pytest

from backend.wintershield import compare, optimizer
from backend.wintershield.baseline import fcfs
from backend.wintershield.geo import haversine_m
from backend.wintershield.metrics import measure
from backend.wintershield.optimizer import PARTIAL, optimize, scaled
from backend.wintershield.planning import Limits, load_snapshot, make_snapshot


@pytest.fixture(params=["blanket", "jacket"])
def snap(request):
    return load_snapshot(request.param)


def rebuild(s, overrides=None):
    return make_snapshot(s["scenario"], s["forecast"], s["weights"], overrides)


def test_byte_identical_inputs(snap, monkeypatch):
    hashes = []

    def observe(fn):
        def recorded(data, **kwargs):
            hashes.append(
                hashlib.sha256(
                    json.dumps(data, separators=(",", ":")).encode()
                ).hexdigest()
            )
            return fn(data, **kwargs)

        return recorded

    monkeypatch.setattr(compare, "fcfs", observe(fcfs))
    original = deepcopy(snap)
    result = compare.compare_plans(snap, solver=observe(optimize))
    assert hashes == [result["input_sha256"]] * 2
    assert snap == original and result["fcfs"] == fcfs(snap)


def test_20_identical(snap):
    expected = compare.encode(optimize(snap))
    for _ in range(19):
        assert compare.encode(optimize(snap)) == expected


def test_stock_routes_slots_units_and_need(snap):
    result = optimize(snap)
    assert result["status"] == "OPTIMAL"
    assert all(stage["status"] == "OPTIMAL" for stage in result["stages"])
    d = snap["scenario"]
    for t in result["trips"]:
        assert type(t["quantity"]) is int and t["quantity"] > 0
        assert t["item"] == d["item"]
        assert d["reachability"][t["origin_id"]][t["shelter_id"]]["reachable"]
        assert (
            next(v for v in d["volunteers"] if v["volunteer_id"] == t["volunteer_id"])[
                "origin_id"
            ]
            == t["origin_id"]
        )
    for rows, field, free in [
        (d["collection_points"], "origin_id", lambda v: v["available"]),
        (d["volunteers"], "volunteer_id", lambda v: v["capacity"] - v["occupied"]),
        (
            d["requests"],
            "demand_id",
            lambda r: r["requested"] - r["committed"] - r["delivered"],
        ),
    ]:
        for row in rows:
            assert sum(
                t["quantity"] for t in result["trips"] if t[field] == row[field]
            ) <= free(row)
    assert result["metrics"]["distance_m"] == sum(
        t["distance_m"] for t in result["trips"]
    )
    assert result["stages"][2]["value"] == sum(
        t["distance_m"] * t["quantity"] for t in result["trips"]
    )


def test_mixed_item_fails(snap):
    snap["scenario"]["requests"][0]["item"] = (
        "jacket" if snap["scenario"]["item"] == "blanket" else "blanket"
    )
    with pytest.raises(ValueError, match="Mixed"):
        optimize(snap)


def test_commitment_and_completed(snap):
    a, b = snap["scenario"]["requests"][:2]
    a.update(delivered=5, committed=a["requested"] - 6)
    b["delivered"] = b["requested"]
    r = optimize(rebuild(snap))
    assert r["needs"][0]["proposed"] <= 1
    assert r["needs"][1]["proposed"] == 0
    assert r["metrics"]["confirmed"] == 5 + b["requested"]
    assert r["stages"][0]["value"] == min(
        (row["proposed"] + row["committed"])
        * 10000
        // (row["requested"] - row["delivered"])
        for row in r["needs"]
        if row["requested"] > row["delivered"]
    )


@pytest.mark.parametrize("cause", ["stale", "missing"])
def test_hold_manual_and_automatic(cause, monkeypatch):
    s = load_snapshot("blanket")
    if cause == "stale":
        s["forecast"]["fetched_at"] = "2026-12-18T14:59:59+05:30"
    else:
        del s["forecast"]["zones"]["Z02"]
    held = rebuild(s)
    if cause == "stale":
        with monkeypatch.context() as mp:
            mp.setattr(optimizer, "_stage", lambda *_: pytest.fail("Should not run"))
            assert optimize(held)["status"] == "NO_ELIGIBLE_DEMAND"
    result = optimize(held)
    assert any(r["shelter_id"] == "S02" and r["reason"] for r in result["held"])
    assert not any(t["shelter_id"] == "S02" for t in result["trips"])
    assert held["scores"]["Z02"]["score"] is None
    fixed = rebuild(s, {"Z02": {"score": 90, "note": "Reviewed the simulated report"}})
    assert optimize(fixed)["needs"][1]["proposed"] > 0


def test_no_route_has_no_variable(snap):
    for row in snap["scenario"]["reachability"].values():
        row["S02"]["reachable"] = False
    state = rebuild(snap)
    _, _, pairs, _ = optimizer._flows(state, Limits(state))
    assert not any(sid == "S02" for _, sid in pairs)
    result = optimize(state)
    assert result["unreachable"][0]["reason"] == "no route"
    assert result["needs"][1]["proposed"] == 0
    assert result["stages"][0]["value"] > 0


def test_capacity_shortage(snap):
    for v in snap["scenario"]["volunteers"]:
        v["occupied"] = v["capacity"]
    r = optimize(rebuild(snap))
    assert r["metrics"]["planned"] == 0
    assert all(row["constraints"] == ["volunteer capacity"] for row in r["needs"])


def tiny(symmetric=False, stock=(2, 2)):
    s = load_snapshot("blanket")
    d = s["scenario"]
    for key in ("zones", "shelters", "requests"):
        d[key] = d[key][:3]
    d["collection_points"] = d["collection_points"][:2]
    d["volunteers"] = d["volunteers"][:2]
    for i, o in enumerate(d["collection_points"]):
        o.update(
            available=stock[i], lat=28.6, lon=77.1 if symmetric else 77.1 + i * 0.04
        )
        d["volunteers"][i]["capacity"] = 3
    for i, (r, site) in enumerate(zip(d["requests"], d["shelters"], strict=True)):
        r["requested"] = [2, 3, 2][i] if not symmetric else 1
        site.update(lat=28.6, lon=77.1 if symmetric else 77.1 + 0.02 * i)
    d["reachability"] = {
        o["origin_id"]: {
            site["shelter_id"]: {
                "straight_line_m": haversine_m(o, site),
                "reachable": True,
            }
            for site in d["shelters"]
        }
        for o in d["collection_points"]
    }
    return rebuild(
        s,
        {
            f"Z{i + 1:02}": {
                "score": 70 if symmetric else score,
                "note": "Tiny enumeration",
            }
            for i, score in enumerate([71, 40, 86])
        },
    )


@pytest.mark.parametrize("stock", [(2, 2), (3, 2), (1, 3), (3, 3)])
def test_brute_force_lexicographic(stock):
    s = tiny(stock=stock)
    d = s["scenario"]
    req = d["requests"]
    distances = [
        d["reachability"][o["origin_id"]][site["shelter_id"]]["straight_line_m"]
        for o in d["collection_points"]
        for site in d["shelters"]
    ]
    best = None
    for x in itertools.product(range(4), repeat=6):
        if sum(x[:3]) > stock[0] or sum(x[3:]) > stock[1]:
            continue
        totals = [x[i] + x[i + 3] for i in range(3)]
        if any(totals[i] > req[i]["requested"] for i in range(3)):
            continue
        floor = min(10000 * totals[i] // req[i]["requested"] for i in range(3))
        priority = sum(totals[i] * [7100, 4000, 8600][i] for i in range(3))
        score = (
            floor,
            priority,
            -sum(x[i] * distances[i] for i in range(6)),
            -sum((i + 1) * x[i] for i in range(6)),
        )
        best = max(score, best) if best else score
    result = optimize(s)
    a, b, c, e = [p["value"] for p in result["stages"]]
    assert (a, b, -c, -e) == best


def test_symmetric_rank():
    s = tiny(True, (1, 0))
    s["scenario"]["requests"].reverse()
    s = rebuild(s, s["overrides"])
    r = optimize(s)
    assert r["trips"][0]["shelter_id"] == "S01"
    assert r["stages"][3]["value"] == 1


def test_zero_high_priority():
    s = tiny()
    for o in s["overrides"].values():
        o["score"] = 20
    result = compare.compare_plans(rebuild(s, s["overrides"]))
    assert result["optimized"]["metrics"]["high_priority_coverage"] == "N/A"
    assert result["comparison"]["delta"]["coverage_pp"]["verdict"] == "N/A"


def test_synthetic_ties_and_regressions():
    s = tiny(stock=(3, 3))
    full = fcfs(s)
    empty = {"metrics": measure(s, [])}
    report = compare.summarize(full, empty)
    assert "coverage_pp" in report["REGRESSIONS"]
    assert "unmet_units" in report["REGRESSIONS"]
    assert "distance_m" in report["IMPROVEMENTS"]
    assert len(compare.summarize(full, full)["TIES"]) == 3


@pytest.mark.parametrize("index", range(4))
def test_feasible_is_partial(monkeypatch, index):
    real = optimizer._stage
    calls = []

    def stage(*args):
        status, value, allocation = real(*args)
        calls.append(status)
        return ("FEASIBLE" if len(calls) == index + 1 else status, value, allocation)

    monkeypatch.setattr(optimizer, "_stage", stage)
    result = optimize(tiny())
    assert len(calls) == index + 1
    assert (
        result["status"] == PARTIAL and result["stages"][index]["status"] == "FEASIBLE"
    )
    assert all(row["status"] == "NOT_RUN" for row in result["stages"][index + 1 :])


def test_scale():
    assert scaled(70.665) == 7067


def test_s02_regression_visible():
    r = compare.compare_plans(load_snapshot("blanket"))
    assert r["S02"]["fcfs_proposed"] == 0 and r["S02"]["optimized_proposed"] == 39
    assert round(r["S02"]["priority"], 2) == 70.67
    assert r["comparison"]["REGRESSIONS"] == ["coverage_pp", "distance_m"]
    assert r["comparison"]["TIES"] == ["unmet_units"]


def test_realized_metrics(snap):
    report = compare.compare_plans(snap)
    m = report["comparison"]
    assert m["IMPROVEMENTS"] == ["minimum_coverage_bp", "unit_metres"]
    assert m["fcfs"]["minimum_coverage_bp"] == 0
    assert (
        m["optimized"]["minimum_coverage_bp"]
        == report["optimized"]["stages"][0]["value"]
    )
    assert m["optimized"]["unit_metres"] == report["optimized"]["stages"][2]["value"]
    assert m["optimized"]["distance_m"] > m["fcfs"]["distance_m"]


def test_later_timeout_preserves_incumbent(monkeypatch):
    real = optimizer._stage
    calls = []

    def stop(*args):
        calls.append(1)
        return real(*args) if len(calls) == 1 else ("UNKNOWN", None, None)

    monkeypatch.setattr(optimizer, "_stage", stop)
    r = compare.compare_plans(tiny())
    assert r["optimized"]["status"] == PARTIAL
    assert (
        r["comparison"]["optimized"]["minimum_coverage_bp"]
        == r["optimized"]["stages"][0]["value"]
    )
    assert r["optimized"]["retry"] and len(calls) == 2


def test_all_held_no_coverage():
    s = load_snapshot("blanket")
    s["forecast"] = {}
    r = compare.compare_plans(rebuild(s))
    assert r["comparison"]["optimized"]["minimum_coverage_bp"] == "N/A"
    assert len(r["optimized"]["held"]) == 10
    assert not r["optimized"]["trips"]
