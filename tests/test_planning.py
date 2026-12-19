import json
from collections import Counter
from copy import deepcopy
from datetime import datetime

import pytest

from backend.wintershield.baseline import fcfs, save
from backend.wintershield.geo import haversine_m
from backend.wintershield.metrics import (
    NA,
    compare,
    measure,
    percentage_point_difference,
)
from backend.wintershield.planning import ROOT, load_snapshot, make_snapshot
from scripts.generate_scenarios import fixtures


@pytest.fixture
def pair():
    snap = load_snapshot("blanket")
    return snap["scenario"], snap["forecast"]


def test_fixture_integrity_and_independent_geometry(pair):
    d, f = pair
    assert [
        len(d[k]) for k in ("zones", "collection_points", "volunteers", "shelters")
    ] == [10, 3, 15, 10]
    assert sum(o["available"] for o in d["collection_points"]) == 500
    assert sum(r["requested"] for r in d["requests"]) == 700
    assert f["source"] == "SIMULATED REPLAY" and f["date"] == "2026-12-18"
    assert haversine_m({"lat": 0, "lon": 0}, {"lat": 0, "lon": 1}) == 111195
    links = [link for row in d["reachability"].values() for link in row.values()]
    assert len(links) == 30 and 0 < sum(t["reachable"] for t in links) < 30
    for name, data in fixtures().items():
        assert json.loads((ROOT / "data" / name).read_text(encoding="utf-8")) == data


def test_order_is_time_then_id_across_offsets(pair):
    d, f = pair
    r1, r2, r3 = d["requests"][:3]
    r1["reported_at"] = "2026-12-15T23:30:00Z"
    r2["reported_at"] = "2026-12-16T04:00:00+05:30"
    r3["reported_at"] = r2["reported_at"]
    d["requests"].reverse()
    out = fcfs(make_snapshot(d, f))
    assert [row["demand_id"] for row in out["needs"][:3]] == ["B02", "B03", "B01"]
    assert out["trips"][0]["demand_id"] == "B02"


@pytest.mark.parametrize("item", ["blanket", "jacket"])
def test_independent_trip_accounting(item):
    snap = load_snapshot(item)
    d = snap["scenario"]
    out = fcfs(snap)
    by_vol, by_origin, by_demand = Counter(), Counter(), Counter()
    carriers = {v["volunteer_id"]: v for v in d["volunteers"]}
    reports = {
        r["demand_id"]: datetime.fromisoformat(r["reported_at"]) for r in d["requests"]
    }
    order = []
    for t in out["trips"]:
        q = t["quantity"]
        assert type(q) is int and q > 0 and t["item"] == item
        oid, sid, vid = t["origin_id"], t["shelter_id"], t["volunteer_id"]
        assert carriers[vid]["origin_id"] == oid
        route = d["reachability"][oid][sid]
        assert route["reachable"] and route["straight_line_m"] == t["distance_m"]
        by_vol[vid] += q
        by_origin[oid] += q
        by_demand[t["demand_id"]] += q
        order.append(reports[t["demand_id"]])
    assert order == sorted(order)
    assert all(
        by_vol[v["volunteer_id"]] <= v["capacity"] - v["occupied"]
        for v in d["volunteers"]
    )
    assert all(
        by_origin[o["origin_id"]] <= o["available"] for o in d["collection_points"]
    )
    for r in out["needs"]:
        assert r["proposed"] == by_demand[r["demand_id"]]
        assert (
            r["remaining"]
            == r["requested"] - r["committed"] - r["delivered"] - r["proposed"]
            >= 0
        )
    assert out["metrics"]["distance_m"] == sum(t["distance_m"] for t in out["trips"])
    assert out["metrics"]["unmet_units"] == sum(r["remaining"] for r in out["needs"])


def test_occupied_capacity_is_unavailable(pair):
    d, f = pair
    for v in d["volunteers"]:
        v["occupied"] = v["capacity"]
    d["volunteers"][0]["occupied"] -= 3
    result = fcfs(make_snapshot(d, f))
    assert result["metrics"]["planned"] == 3
    assert result["needs"][0]["constraints"] == ["capacity"]


def test_completed_and_committed_units_locked(pair):
    d, f = pair
    first = next(r for r in d["requests"] if r["demand_id"] == "B05")
    first.update(delivered=20, committed=25)
    result = fcfs(make_snapshot(d, f))
    assert result["needs"][0]["proposed"] == 5
    m = result["metrics"]
    assert m["planned"] + m["confirmed"] + m["committed"] + m["unmet_units"] == 700


def test_held_and_unreachable_are_separate(pair):
    d, f = pair
    for row in d["reachability"].values():
        row["S01"]["reachable"] = False
    del f["zones"]["Z05"]
    result = fcfs(make_snapshot(d, f))
    assert result["metrics"]["held_demand_ids"] == ["B05"]
    assert result["metrics"]["unreachable_demand_ids"] == ["B01"]
    assert not any(t["demand_id"] in {"B01", "B05"} for t in result["trips"])
    reviewed = make_snapshot(
        d, f, overrides={"Z05": {"score": 80, "note": "Coordinator review"}}
    )
    assert fcfs(reviewed)["needs"][0]["proposed"] == 50


@pytest.mark.parametrize("bad", [1.5, -1, True, "12"])
def test_reject_invalid_counts(pair, bad):
    d, f = pair
    for group, field in [
        ("requests", "requested"),
        ("volunteers", "capacity"),
        ("collection_points", "available"),
    ]:
        copy = deepcopy(d)
        copy[group][0][field] = bad
        with pytest.raises(ValueError):
            make_snapshot(copy, f)


def test_reject_mixed_items(pair):
    d, f = pair
    for group in ["requests", "collection_points"]:
        copy = deepcopy(d)
        copy[group][0]["item"] = "jacket"
        with pytest.raises(ValueError, match="Mixed"):
            make_snapshot(copy, f)
    with pytest.raises(ValueError):
        measure(load_snapshot("blanket"), fcfs(load_snapshot("jacket"))["trips"])


def test_invalid_candidate_is_not_scored():
    snap = load_snapshot("blanket")
    trip = fcfs(snap)["trips"][0]
    for field, value in (
        ("quantity", 1.5),
        ("quantity", 900),
        ("distance_m", 0),
        ("volunteer_id", "unknown"),
    ):
        with pytest.raises(ValueError):
            measure(snap, [{**trip, field: value}])


def test_threshold_zero_denominator_and_difference(pair):
    d, f = pair
    all_low = {
        z["zone_id"]: {"score": 69.99, "note": "Threshold test"} for z in d["zones"]
    }
    snap = make_snapshot(d, f, overrides=all_low)
    m = fcfs(snap)["metrics"]
    assert (
        m["high_priority_coverage"] == NA
        and compare(m, m)["coverage_pp"]["verdict"] == NA
    )
    all_low["Z05"]["score"] = 70
    m = fcfs(make_snapshot(d, f, overrides=all_low))["metrics"]
    assert m["high_priority_requested"] == 50 and m["high_priority_coverage"] == 1
    assert percentage_point_difference(0.65, 0.80) == 15
    assert percentage_point_difference(0.70, 0.65) == -5


def test_compare_distinguishes_ties_and_regressions():
    snap = load_snapshot("blanket")
    full = fcfs(snap)["metrics"]
    empty = measure(snap, [])
    assert all(v["verdict"] == "TIE" for v in compare(full, full).values())
    report = compare(full, empty)
    assert report["coverage_pp"]["verdict"] == "REGRESSION"
    assert report["unmet_units"]["verdict"] == "REGRESSION"
    assert report["distance_m"]["verdict"] == "IMPROVEMENT"
    with pytest.raises(ValueError):
        compare(full, fcfs(load_snapshot("jacket"))["metrics"])


def test_same_item_different_input_rejected(pair):
    d, f = pair
    original = make_snapshot(d, f)
    d["collection_points"][0]["available"] -= 1
    revised = make_snapshot(d, f)
    with pytest.raises(ValueError):
        compare(fcfs(original)["metrics"], fcfs(revised)["metrics"])
    original["scenario"]["requests"][0]["requested"] += 1
    with pytest.raises(ValueError, match="changed"):
        fcfs(original)


@pytest.mark.parametrize("item", ["blanket", "jacket"])
def test_repeatable_export_and_frozen_outputs(item, tmp_path):
    assert save(tmp_path / "a", item) == save(tmp_path / "b", item)
    for suffix in ("snapshot", "fcfs"):
        name = f"{item}_{suffix}.json"
        first = (tmp_path / "a" / name).read_bytes()
        assert (
            first
            == (tmp_path / "b" / name).read_bytes()
            == (ROOT / "results" / name).read_bytes()
        )
    snapshot = json.loads((tmp_path / "a" / f"{item}_snapshot.json").read_bytes())
    assert fcfs(snapshot) == json.loads(
        (tmp_path / "a" / f"{item}_fcfs.json").read_bytes()
    )


@pytest.mark.parametrize("replay", [None, "not valid JSON", '{"source":"undated"}'])
def test_replay_read_failure_holds_all(tmp_path, monkeypatch, replay):
    from backend.wintershield import planning

    data = tmp_path / "data"
    data.mkdir()
    (data / "delhi_scenario.json").write_bytes(
        (ROOT / "data" / "delhi_scenario.json").read_bytes()
    )
    if replay is not None:
        (data / "forecast_replay.json").write_text(replay)
    monkeypatch.setattr(planning, "ROOT", tmp_path)
    snap = planning.load_snapshot("blanket")
    assert all(
        s["status"] == "HOLD" and s["score"] is None for s in snap["scores"].values()
    )
    result = fcfs(snap)
    assert result["trips"] == []
    assert result["metrics"]["unmet_units"] == 700
    assert len(result["metrics"]["held_demand_ids"]) == 10
