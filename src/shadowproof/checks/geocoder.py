"""Offline reverse geocoder backed by bundled cities_min.json."""

from functools import lru_cache
import json
import math
from typing import Any

from shadowproof.core.paths import get_package_dir


def _haversine_km_fast(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 6371.0088 * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


@lru_cache(maxsize=1)
def _load_cities() -> list[dict[str, Any]]:
    p = get_package_dir() / "data" / "cities_min.json"
    if not p.exists():
        return []
    raw: list[dict[str, Any]] = json.loads(p.read_text(encoding="utf-8"))
    return raw


def nearest_place(lat: float, lon: float, max_km: float = 150.0) -> str | None:
    """Return 'City, CC' for the nearest city within max_km, else None."""
    cities = _load_cities()
    best_dist = float("inf")
    best_label: str | None = None
    for c in cities:
        if abs(c["lat"] - lat) > 2.5 or abs(c["lon"] - lon) > 2.5:
            continue
        d = _haversine_km_fast(lat, lon, float(c["lat"]), float(c["lon"]))
        if d < best_dist:
            best_dist = d
            best_label = f"{c['name']}, {c['country']}"
    if best_dist <= max_km:
        return best_label
    return None
