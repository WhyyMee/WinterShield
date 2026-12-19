"""Frozen planning input and feasibility checks shared by FCFS and future solvers."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from .geo import haversine_m
from .scoring import instant, load_weights, number, score_zone

ROOT = Path(__file__).resolve().parents[2]
FILES = {"blanket": "delhi_scenario.json", "jacket": "jackets_scenario.json"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fingerprint(data):
    raw = json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def count(value, *, positive=False):
    if type(value) is not int or value < int(positive):
        raise ValueError("Expected whole units in range")
    return value


def index(rows, key):
    result = {}
    for row in rows:
        name = row[key]
        if not isinstance(name, str) or not name or name in result:
            raise ValueError(f"Missing or duplicate {key}")
        result[name] = row
    return result


def validate_scenario(d):
    item = d["item"]
    if item not in FILES:
        raise ValueError("Unknown item")
    clock = instant(d["as_of"])
    zones = index(d["zones"], "zone_id")
    points = index(d["collection_points"], "origin_id")
    shelters = index(d["shelters"], "shelter_id")
    matrix = d["reachability"]
    count(d["radius_m"], positive=True)
    for p in [*points.values(), *shelters.values()]:
        if not all(
            number(p[k]) and abs(p[k]) <= limit
            for k, limit in (("lat", 90), ("lon", 180))
        ):
            raise ValueError("Bad coordinates")
    if set(matrix) != set(points):
        raise ValueError("Incomplete matrix")
    for oid, p in points.items():
        if p["item"] != item:
            raise ValueError("Mixed stock items")
        count(p["available"])
        if set(matrix[oid]) != set(shelters):
            raise ValueError("Incomplete reachability row")
        for sid, s in shelters.items():
            link = matrix[oid][sid]
            distance = count(link["straight_line_m"])
            if distance != haversine_m(p, s):
                raise ValueError("Incorrect distance")
            if type(link["reachable"]) is not bool or (
                link["reachable"] and distance > d["radius_m"]
            ):
                raise ValueError("Invalid route")
    for v in index(d["volunteers"], "volunteer_id").values():
        if v["origin_id"] not in points or count(v["occupied"]) > count(
            v["capacity"], positive=True
        ):
            raise ValueError("Invalid volunteer origin or occupied capacity")
    for r in index(d["requests"], "demand_id").values():
        if r["item"] != item:
            raise ValueError("Mixed request items")
        if (
            r["zone_id"] not in zones
            or shelters[r["shelter_id"]]["zone_id"] != r["zone_id"]
        ):
            raise ValueError("Inconsistent zone")
        if count(r["delivered"]) + count(r["committed"]) > count(r["requested"]):
            raise ValueError("Demand overcommitted")
        if instant(r["reported_at"]) > clock:
            raise ValueError("Report in the future")


def make_snapshot(scenario, forecast, weights=None, overrides=None):
    validate_scenario(scenario)
    weights = load_weights() if weights is None else weights
    overrides = overrides or {}
    scores = {
        z["zone_id"]: score_zone(
            z,
            scenario["requests"],
            forecast,
            as_of=scenario["as_of"],
            weights=weights,
            manual_override=overrides.get(z["zone_id"]),
        )
        for z in scenario["zones"]
    }
    if set(overrides) - set(scores):
        raise ValueError("Unknown override zone")
    data = deepcopy(
        {
            "scenario": scenario,
            "forecast": forecast,
            "weights": weights,
            "overrides": overrides,
            "scores": scores,
        }
    )
    return {"snapshot_id": fingerprint(data), **data}


def load_snapshot(item):
    scenario = read_json(ROOT / "data" / FILES[item])
    if scenario["item"] != item or scenario["forecast_file"] != "forecast_replay.json":
        raise ValueError("Wrong scenario or replay reference")
    try:
        forecast = read_json(ROOT / "data" / "forecast_replay.json")
    except (OSError, UnicodeError, json.JSONDecodeError):
        forecast = {}
    if (
        not isinstance(forecast, dict)
        or forecast.get("source") != "SIMULATED REPLAY"
        or forecast.get("date") != scenario["as_of"][:10]
    ):
        forecast = {
            "error": "Missing, unreadable or incorrectly labeled forecast replay"
        }
    return make_snapshot(scenario, forecast)


class Limits:
    """One unit occupies one slot. Each trip is one volunteer, origin and request."""

    def __init__(self, snapshot):
        if snapshot["snapshot_id"] != fingerprint(
            {k: v for k, v in snapshot.items() if k != "snapshot_id"}
        ):
            raise ValueError("Snapshot changed")
        d = snapshot["scenario"]
        self.item = d["item"]
        self.matrix = d["reachability"]
        self.requests = index(d["requests"], "demand_id")
        self.volunteers = index(d["volunteers"], "volunteer_id")
        self.stock = {p["origin_id"]: p["available"] for p in d["collection_points"]}
        self.slots = {
            v: x["capacity"] - x["occupied"] for v, x in self.volunteers.items()
        }
        self.need = {
            k: r["requested"] - r["delivered"] - r["committed"]
            for k, r in self.requests.items()
        }
        self.held = {
            k
            for k, r in self.requests.items()
            if snapshot["scores"][r["zone_id"]]["status"] in ("HOLD", "NO_NEED")
        }

    def routes(self, did):
        sid = self.requests[did]["shelter_id"]
        return sorted(
            (row[sid]["straight_line_m"], o)
            for o, row in self.matrix.items()
            if row[sid]["reachable"]
        )

    def carriers(self, origin):
        return [
            v
            for v, row in self.volunteers.items()
            if row["origin_id"] == origin and self.slots[v] > 0
        ]

    def consume(self, trip):
        did, oid, vid = trip["demand_id"], trip["origin_id"], trip["volunteer_id"]
        q = count(trip["quantity"], positive=True)
        if (
            trip["item"] != self.item
            or did not in self.requests
            or did in self.held
            or trip["shelter_id"] != self.requests[did]["shelter_id"]
            or (count(trip["distance_m"]), oid) not in self.routes(did)
            or vid not in self.carriers(oid)
        ):
            raise ValueError("Ineligible item, request, route or carrier")
        if q > min(self.stock[oid], self.slots[vid], self.need[did]):
            raise ValueError("Stock, capacity or need exceeded")
        self.stock[oid] -= q
        self.slots[vid] -= q
        self.need[did] -= q

    def blockers(self, did):
        if not self.need[did]:
            return []
        if did in self.held:
            return ["priority_hold"]
        routes = self.routes(did)
        if not routes:
            return ["unreachable"]
        blocked = set()
        for _, oid in routes:
            if not self.stock[oid]:
                blocked.add("stock")
            elif not self.carriers(oid):
                blocked.add("capacity")
        return sorted(blocked)
