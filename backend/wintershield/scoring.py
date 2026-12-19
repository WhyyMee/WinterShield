"""Transparent planning priority. No medical or emergency validation."""

import json
import math
from datetime import datetime, timedelta
from pathlib import Path

WEIGHTS_PATH = Path(__file__).resolve().parents[2] / "config" / "score_weights.json"
FACTORS = {"cold", "vulnerability", "unmet", "wind", "waiting"}


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def instant(value):
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("Expected an ISO timestamp with an offset")
    time = datetime.fromisoformat(value)
    if time.utcoffset() is None:
        raise ValueError("Timestamp has no UTC offset")
    return time


def clamp(x):
    return min(1.0, max(0.0, x))


def load_weights():
    return json.loads(WEIGHTS_PATH.read_text(encoding="utf-8"))


def score_zone(zone, requests, forecast, *, as_of, weights=None, manual_override=None):
    """Use all zone requests, including commitments as outstanding until delivered.

    A null last_delivery_at explicitly means first report. An absent key is unknown.
    A forecast is a complete hourly window starting at the planning instant.
    """
    weights = load_weights() if weights is None else weights
    if (
        set(weights) != FACTORS
        or not all(number(w) and w >= 0 for w in weights.values())
        or sum(weights.values()) != 100
    ):
        raise ValueError("Five non-negative factor weights must total 100")
    now = instant(as_of)
    zid = zone["zone_id"]
    forecast = forecast if isinstance(forecast, dict) else {}
    issues = []
    if forecast.get("error"):
        issues.append(str(forecast["error"]))
    raw = {
        "vulnerability": zone.get("vulnerability"),
        "last_delivery_at": zone.get("last_delivery_at"),
    }
    result = {
        "zone_id": zid,
        "status": "HOLD",
        "score": None,
        "source": forecast.get("source"),
        "fetched_at": forecast.get("fetched_at"),
        "forecast_start": forecast.get("forecast_start"),
        "as_of": as_of,
        "inputs": raw,
        "normalized": {},
        "contributions": {},
        "issues": issues,
        "reason": None,
    }
    rows = [r for r in (requests or []) if r.get("zone_id") == zid]
    outstanding = None
    if not rows or any(
        type(r.get(k)) is not int for r in rows for k in ("requested", "delivered")
    ):
        issues.append("Missing or invalid request totals")
    else:
        if any(not 0 <= r["delivered"] <= r["requested"] for r in rows):
            raise ValueError("Invalid requested or delivered quantity")
        total = sum(r["requested"] for r in rows)
        outstanding = total - sum(r["delivered"] for r in rows)
        raw.update(requested=total, outstanding=outstanding)
        if outstanding == 0:
            return {**result, "status": "NO_NEED", "reason": "No outstanding demand"}
        raw["unmet_share"] = outstanding / total

    if not number(raw["vulnerability"]):
        issues.append("Missing or invalid vulnerability")
    try:
        last = zone["last_delivery_at"]
        if last is None:
            since = min(
                instant(r.get("reported_at"))
                for r in rows
                if r["requested"] > r["delivered"]
            )
            raw["wait_source"] = "oldest outstanding report"
        else:
            since = instant(last)
            raw["wait_source"] = "last delivery"
        if since > now:
            raise ValueError("Future waiting time")
        raw["wait_from"] = since.isoformat()
        raw["wait_hours"] = (now - since).total_seconds() / 3600
    except (KeyError, ValueError, TypeError):
        issues.append("Missing or invalid waiting-time input")

    if not isinstance(result["source"], str) or not result["source"].strip():
        issues.append("Missing forecast source")
    try:
        age = now - instant(result["fetched_at"])
        if age > timedelta(hours=3):
            issues.append("Stale forecast older than 3 hours")
        elif age < timedelta(0):
            issues.append("Forecast fetch time is in the future")
    except ValueError:
        issues.append("Missing or invalid forecast fetch time")
    try:
        if instant(result["forecast_start"]) != now or forecast.get("step_hours") != 1:
            raise ValueError("Wrong forecast window")
    except ValueError:
        issues.append("Missing or misaligned 12-hour window")
    zones = forecast.get("zones")
    series = zones.get(zid) if isinstance(zones, dict) else None
    if not isinstance(series, dict):
        series = {}
    for key, field, aggregate in (
        ("temperature_c", "min_c_12h", min),
        ("wind_kmh", "max_wind_kmh_12h", max),
    ):
        values = series.get(key)
        if (
            not isinstance(values, list)
            or len(values) != 12
            or not all(number(v) for v in values)
        ):
            issues.append("Missing or invalid 12-hour " + key)
        else:
            raw[field] = aggregate(values)

    if not issues:
        factors = {
            "cold": (15 - raw["min_c_12h"]) / 15,
            "vulnerability": raw["vulnerability"],
            "unmet": raw["unmet_share"],
            "wind": raw["max_wind_kmh_12h"] / 40,
            "waiting": raw["wait_hours"] / 48,
        }
        result["normalized"] = {k: clamp(v) for k, v in factors.items()}
        result["contributions"] = {
            k: weights[k] * v for k, v in result["normalized"].items()
        }
        result["score"] = math.fsum(result["contributions"].values())
        result["status"] = (
            "REPLAY" if result["source"] == "SIMULATED REPLAY" else "RANKED"
        )
    else:
        result["reason"] = " | ".join(issues)

    if manual_override is not None:
        score = manual_override.get("score")
        note = manual_override.get("note")
        if (
            not number(score)
            or not 0 <= score <= 100
            or not isinstance(note, str)
            or not note.strip()
        ):
            raise ValueError("Manual priority requires 0–100 and a nonblank note")
        expiry = manual_override.get("valid_until")
        if expiry is not None and instant(expiry) <= now:
            raise ValueError("Manual priority expired")
        if outstanding is None:
            raise ValueError("Manual priority cannot repair unknown demand")
        result.update(
            status="MANUAL",
            score=score,
            reason=note.strip(),
            valid_until=expiry,
            automatic_score=result["score"],
        )
    return result
