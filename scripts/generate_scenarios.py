"""Regenerate the synthetic fixtures. No planner or priority score is consulted."""

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from backend.wintershield.geo import haversine_m

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261218
CLOCK = datetime.fromisoformat("2026-12-18T18:00:00+05:30")
RADIUS_M = 17000
ZONES = [
    ("North Ridge", 28.685, 77.218),
    ("Yamuna East", 28.649, 77.301),
    ("Central Gate", 28.636, 77.218),
    ("West Garden", 28.648, 77.112),
    ("South Park", 28.536, 77.216),
    ("Outer North", 28.730, 77.119),
    ("Lake East", 28.602, 77.293),
    ("Southwest Field", 28.584, 77.055),
    ("Market Road", 28.618, 77.154),
    ("South River", 28.541, 77.286),
]
ORIGINS = [
    ("O1", "Ridge collection point", 28.682, 77.183),
    ("O2", "River collection point", 28.597, 77.264),
    ("O3", "Garden collection point", 28.612, 77.098),
]
NOTICE = "SIMULATED DATA • Fictional locations and counts. Planning only. No validated medical or emergency use."


def stream(name):
    return random.Random(f"{SEED}/{name}")


def replay():
    rng = stream("weather")
    series = {}
    # Fixed overnight shape, independently sampled local minimum and peak wind.
    for i in range(1, 11):
        low = rng.randint(2, 10)
        peak = rng.randint(12, 34)
        series[f"Z{i:02}"] = {
            "temperature_c": [low + d for d in (8, 7, 6, 5, 4, 3, 3, 2, 2, 1, 1, 0)],
            "wind_kmh": [peak - d for d in (5, 4, 3, 2, 0, 2, 6, 4, 3, 1, 4, 7)],
        }
    return {
        "source": "SIMULATED REPLAY",
        "notice": NOTICE,
        "date": CLOCK.date().isoformat(),
        "seed": SEED,
        "fetched_at": (CLOCK - timedelta(minutes=30)).isoformat(),
        "forecast_start": CLOCK.isoformat(),
        "step_hours": 1,
        "zones": series,
    }


def scenario(item):
    blanket = item == "blanket"
    stock = [175, 165, 160] if blanket else [65, 55, 60]
    quantities = (
        [40, 50, 55, 60, 65, 70, 75, 85, 95, 105]
        if blanket
        else [10, 12, 16, 18, 20, 22, 24, 30, 36, 42]
    )
    stream(item + "/units").shuffle(quantities)
    ages = stream(item + "/arrival").sample(range(1, 49), 10)
    support = stream("support")
    capacity = stream("capacity")
    zones = []
    shelters = []
    requests = []
    for i, (name, lat, lon) in enumerate(ZONES, 1):
        zid, sid = f"Z{i:02}", f"S{i:02}"
        zones.append(
            {
                "zone_id": zid,
                "name": name,
                "vulnerability": support.randint(20, 85) / 100,
                "last_delivery_at": None,
            }
        )
        shelters.append(
            {
                "shelter_id": sid,
                "zone_id": zid,
                "name": name + " Shelter",
                "lat": lat,
                "lon": lon,
            }
        )
        requests.append(
            {
                "demand_id": item[0].upper() + f"{i:02}",
                "item": item,
                "zone_id": zid,
                "shelter_id": sid,
                "requested": quantities[i - 1],
                "delivered": 0,
                "committed": 0,
                "reported_at": (CLOCK - timedelta(hours=ages[i - 1])).isoformat(),
            }
        )
    origins = [
        {
            "origin_id": oid,
            "name": name,
            "lat": lat,
            "lon": lon,
            "item": item,
            "available": units,
        }
        for (oid, name, lat, lon), units in zip(ORIGINS, stock, strict=True)
    ]
    matrix = {}
    for o in origins:
        row = {}
        for s in shelters:
            distance = haversine_m(o, s)
            row[s["shelter_id"]] = {
                "straight_line_m": distance,
                "reachable": distance <= RADIUS_M,
            }
        matrix[o["origin_id"]] = row
    volunteers = [
        {
            "volunteer_id": f"V{i + 1:02}",
            "origin_id": origins[i % 3]["origin_id"],
            "capacity": capacity.choice([30, 35, 40, 45, 50]),
            "occupied": 0,
        }
        for i in range(15)
    ]
    return {
        "scenario_id": f"delhi_{item}_v1",
        "notice": NOTICE,
        "simulated": True,
        "seed": SEED,
        "item": item,
        "as_of": CLOCK.isoformat(),
        "forecast_file": "forecast_replay.json",
        "radius_m": RADIUS_M,
        "zones": zones,
        "collection_points": origins,
        "shelters": shelters,
        "volunteers": volunteers,
        "requests": requests,
        "reachability": matrix,
    }


def fixtures():
    return {
        "delhi_scenario.json": scenario("blanket"),
        "jackets_scenario.json": scenario("jacket"),
        "forecast_replay.json": replay(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare without overwriting the frozen inputs",
    )
    args = parser.parse_args()
    for name, data in fixtures().items():
        path = ROOT / "data" / name
        raw = (
            json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        ).encode()
        if args.check:
            if not path.exists() or path.read_bytes() != raw:
                raise SystemExit(f"Fixture differs: {path}")
            print("Verified", name)
        else:
            path.write_bytes(raw)
            print("Generated", name)


if __name__ == "__main__":
    main()
