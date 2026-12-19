"""One explicit forecast window per isolated local run. No background data swaps."""

from datetime import UTC, datetime, timedelta
import json
import math
from urllib.parse import urlencode
from urllib.request import urlopen


def fetch(shelters, now=None, opener=urlopen):
    now = now or datetime.now(UTC)
    params = urlencode(
        {
            "latitude": ",".join(str(r["lat"]) for r in shelters),
            "longitude": ",".join(str(r["lon"]) for r in shelters),
            "hourly": "temperature_2m,wind_speed_10m",
            "timezone": "GMT",
            "forecast_days": 2,
            "wind_speed_unit": "kmh",
            "temperature_unit": "celsius",
        }
    )
    try:
        with opener(
            "https://api.open-meteo.com/v1/forecast?" + params, timeout=7
        ) as res:
            body = json.load(res)
        if not isinstance(body, list) or len(body) != len(shelters):
            raise ValueError("Incomplete location set")
    except (OSError, ValueError, TypeError):
        return {
            "source": "Open-Meteo",
            "error": "Open-Meteo fetch failed",
            "zones": {},
            "fetched_at": None,
        }
    zones = {}
    start = now.replace(minute=0, second=0, microsecond=0)
    for shelter, result in zip(shelters, body, strict=True):
        try:
            h = result["hourly"]
            k = h["time"].index(start.strftime("%Y-%m-%dT%H:00"))
            if h["time"][k : k + 12] != [
                (start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00")
                for i in range(12)
            ]:
                continue
            zone = {
                "temperature_c": h["temperature_2m"][k : k + 12],
                "wind_kmh": h["wind_speed_10m"][k : k + 12],
            }
            if (
                all(
                    len(v) == 12
                    and all(type(x) in (int, float) and math.isfinite(x) for x in v)
                    for v in zone.values()
                )
                and min(zone["wind_kmh"]) >= 0
            ):
                zones[shelter["zone_id"]] = zone
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return {
        "source": "Open-Meteo",
        "fetched_at": now.isoformat(),
        "forecast_start": now.isoformat(),
        "first_hour_utc": start.isoformat(),
        "step_hours": 1,
        "zones": zones,
    }
