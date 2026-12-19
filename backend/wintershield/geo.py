"""One straight-line distance convention for fixtures and validation."""

from math import asin, cos, radians, sin, sqrt


def haversine_m(a, b):
    lat1, lat2 = radians(a["lat"]), radians(b["lat"])
    dlon = radians(b["lon"] - a["lon"])
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return round(2 * 6371008.8 * asin(sqrt(min(1, h))))
