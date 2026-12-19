from copy import deepcopy

import pytest

from backend.wintershield.planning import load_snapshot
from backend.wintershield.scoring import score_zone


@pytest.fixture
def case():
    snapshot = load_snapshot("blanket")
    d = snapshot["scenario"]
    return {
        "zone": d["zones"][0],
        "requests": d["requests"],
        "forecast": snapshot["forecast"],
        "as_of": d["as_of"],
    }


def test_hand_checked_first_zone(case):
    r = score_zone(**case)
    assert r["source"] == "SIMULATED REPLAY" and r["status"] == "REPLAY"
    assert r["fetched_at"] == "2026-12-18T17:30:00+05:30"
    assert r["inputs"]["wait_hours"] == 42
    assert r["contributions"] == {
        "cold": 16,
        "vulnerability": 5,
        "unmet": 25,
        "wind": 7.25,
        "waiting": 8.75,
    }
    assert r["score"] == 62


def test_maximum_and_clamping(case):
    case["zone"]["vulnerability"] = 1.1
    case["zone"]["last_delivery_at"] = "2026-12-12T06:00:00Z"
    series = case["forecast"]["zones"]["Z01"]
    series["temperature_c"][4] = -15
    series["wind_kmh"][7] = 80
    result = score_zone(**case)
    assert result["score"] == 100
    assert list(result["normalized"].values()) == [1] * 5


def test_lower_clamp_and_zero_need_exclusion(case):
    case["zone"]["vulnerability"] = -0.1
    case["zone"]["last_delivery_at"] = case["as_of"]
    case["forecast"]["zones"]["Z01"] = {
        "temperature_c": [22] * 12,
        "wind_kmh": [0] * 12,
    }
    assert score_zone(**case)["score"] == 25
    case["requests"][0]["delivered"] = case["requests"][0]["requested"]
    result = score_zone(**case)
    assert result["status"] == "NO_NEED" and result["score"] is None


def test_aggregate_across_zone_and_use_last_delivery(case):
    r = case["requests"][0]
    r.update(requested=50, delivered=10, committed=10)
    case["requests"].append(
        {**r, "demand_id": "other", "requested": 150, "delivered": 40}
    )
    case["zone"]["last_delivery_at"] = "2026-12-18T00:30:00Z"
    result = score_zone(**case)
    assert result["inputs"]["unmet_share"] == 0.75
    assert result["inputs"]["wait_hours"] == 12
    assert result["contributions"]["unmet"] == 18.75


def test_strict_forecast_cutoff(case):
    case["forecast"]["fetched_at"] = "2026-12-18T09:30:00Z"
    assert score_zone(**case)["score"] == 62
    case["forecast"]["fetched_at"] = "2026-12-18T09:29:59Z"
    result = score_zone(**case)
    assert result["status"] == "HOLD" and result["score"] is None
    assert "Stale" in result["reason"]


@pytest.mark.parametrize(
    "missing",
    [
        "forecast",
        "source",
        "fetched_at",
        "forecast_start",
        "temperature_c",
        "wind_kmh",
        "vulnerability",
        "last_delivery_at",
        "reported_at",
        "delivered",
        "requested",
        "zone_series",
    ],
)
def test_missing_input_never_silently_scores_zero(case, missing):
    if missing == "forecast":
        case["forecast"] = None
    elif missing in ("temperature_c", "wind_kmh"):
        case["forecast"]["zones"]["Z01"][missing][3] = None
    elif missing == "zone_series":
        del case["forecast"]["zones"]["Z01"]
    elif missing in case["zone"]:
        del case["zone"][missing]
    elif missing in case["requests"][0]:
        del case["requests"][0][missing]
    else:
        del case["forecast"][missing]
    result = score_zone(**case)
    assert result["status"] == "HOLD" and result["score"] is None and result["reason"]


def test_manual_decision_preserves_original_warning(case):
    case["forecast"] = None
    manual = {"score": 88, "note": "Reviewed by demo coordinator"}
    r = score_zone(**case, manual_override=manual)
    assert (r["score"], r["status"], r["reason"]) == (88, "MANUAL", manual["note"])
    assert r["issues"] and r["automatic_score"] is None


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"score": 55},
        {"score": 55, "note": "  "},
        {"score": 101, "note": "x"},
        {"score": False, "note": "x"},
        {"score": 75, "note": "x", "valid_until": "2026-12-18T11:00:00Z"},
    ],
)
def test_reject_invalid_override(case, bad):
    with pytest.raises(ValueError):
        score_zone(**case, manual_override=bad)


def test_inputs_not_modified(case):
    prior = deepcopy(case)
    score_zone(**case)
    assert case == prior
