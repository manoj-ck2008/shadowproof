"""Geospatial check: Plant geofence polygon/radius, device-aware velocity, and offline geocoding."""

from datetime import datetime, timezone
import math
from typing import Any

from shadowproof.checks.common import step_assumption, step_calc, step_input, step_result, step_rule
from shadowproof.checks.geocoder import nearest_place
from shadowproof.core.config import GeoThresholds
from shadowproof.core.models import CheckResult, Evidence, ExifInfo, Status, Step

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute Great Circle distance between two points on Earth in kilometers."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def compute_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute forward azimuth bearing in degrees (0..360)."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_lambda = math.radians(lon2 - lon1)

    y = math.sin(delta_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lambda)
    bearing = math.degrees(math.atan2(y, x))
    return round((bearing + 360.0) % 360.0, 1)


def _bearing_to_compass(deg: float) -> str:
    dirs = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    idx = int(((deg + 11.25) % 360.0) / 22.5)
    return dirs[idx]


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ring_contains(lat: float, lon: float, ring: list[tuple[float, float]]) -> bool:
    if len(ring) < 3:
        return False
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        yi, xi = ring[i]
        yj, xj = ring[j]
        intersect = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-12) + xi
        )
        if intersect:
            inside = not inside
        j = i
    return inside


def point_in_polygon(lat: float, lon: float, polygon_geojson: dict[str, Any] | None) -> bool:
    """Deterministic Ray-Casting Point-in-Polygon over GeoJSON Polygon/MultiPolygon including holes."""
    if not polygon_geojson:
        return False
    geom = polygon_geojson.get("geometry", polygon_geojson)
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    polygons = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
    for poly in polygons:
        if not poly:
            continue
        outer = [(float(pt[1]), float(pt[0])) for pt in poly[0]]
        if not _ring_contains(lat, lon, outer):
            continue
        in_hole = any(
            _ring_contains(lat, lon, [(float(pt[1]), float(pt[0])) for pt in hole])
            for hole in poly[1:]
        )
        if not in_hole:
            return True
    return False


def _device_signature(exif: ExifInfo | None) -> str:
    if not exif:
        return ""
    make = (exif.make or "").strip()
    model = (exif.model or "").strip()
    return f"{make}|{model}".strip("|").lower()


def check_geo(
    evidence_list: list[Evidence],
    plant_lat: float,
    plant_lon: float,
    thresholds: GeoThresholds | None = None,
    screening_note: str | None = None,
    plant_polygon_geojson: dict[str, Any] | None = None,
) -> list[CheckResult]:
    """Check plant distance/geofence per photo and device-aware travel speed across consecutive photos."""
    t = thresholds or GeoThresholds()
    results: list[CheckResult] = []

    photos = [e for e in evidence_list if e.kind == "photo"]
    plant_unspecified = plant_lat == 0.0 and plant_lon == 0.0 and not plant_polygon_geojson
    points_data: list[dict[str, Any]] = []

    for p in photos:
        exif = p.exif or ExifInfo()
        if exif.lat is None or exif.lon is None:
            results.append(
                CheckResult(
                    id="geo",
                    question="places_times",
                    scope="item",
                    evidence_ids=[p.id],
                    status="info",
                    title=f"Geotag missing for {p.id}",
                    summary=f"Photo {p.id} has no GPS coordinates; plant distance not assessed.",
                    derivation=[
                        step_input(f"Photo {p.id} lacks GPS tags in EXIF."),
                        step_result("Plant proximity cannot be evaluated without coordinates."),
                    ],
                    data={"distance_m": None},
                    source="deterministic",
                    threshold_note=screening_note,
                )
            )
            continue

        if plant_unspecified:
            points_data.append(
                {
                    "evidence_id": p.id,
                    "lat": exif.lat,
                    "lon": exif.lon,
                    "distance_m": None,
                    "bearing_deg": None,
                    "compass": None,
                    "nearest_place": nearest_place(exif.lat, exif.lon),
                    "inside_polygon": False,
                    "device": _device_signature(exif) or None,
                }
            )
            results.append(
                CheckResult(
                    id="geo",
                    question="places_times",
                    scope="item",
                    evidence_ids=[p.id],
                    status="info",
                    title=f"Plant coordinates not specified for {p.id}",
                    summary="Facility coordinates were not provided; plant proximity check skipped.",
                    derivation=[
                        step_input("Registered plant latitude/longitude not recorded."),
                        step_result("Proximity evaluation skipped until facility coordinates are supplied."),
                    ],
                    data={"distance_m": None, "lat": exif.lat, "lon": exif.lon},
                    source="deterministic",
                    threshold_note=screening_note,
                )
            )
            continue

        inside_poly = point_in_polygon(exif.lat, exif.lon, plant_polygon_geojson)
        dist_km = 0.0 if inside_poly else haversine_km(plant_lat, plant_lon, exif.lat, exif.lon)
        dist_m = dist_km * 1000.0
        bearing = compute_bearing_deg(plant_lat, plant_lon, exif.lat, exif.lon)
        compass = _bearing_to_compass(bearing)
        place = nearest_place(exif.lat, exif.lon)
        place_note = f" (near {place})" if place else ""

        points_data.append(
            {
                "evidence_id": p.id,
                "lat": exif.lat,
                "lon": exif.lon,
                "distance_m": round(dist_m, 1),
                "bearing_deg": bearing,
                "compass": compass,
                "nearest_place": place,
                "inside_polygon": inside_poly,
                "device": _device_signature(exif) or None,
            }
        )

        derivation = [
            step_input(f"Photo {p.id} geotag: {exif.lat:.4f}, {exif.lon:.4f}{place_note}."),
            step_input(f"Registered plant location: {plant_lat:.4f}, {plant_lon:.4f}."),
            step_calc(
                "Inside registered facility geofence polygon (0 m)."
                if inside_poly
                else f"Computed Haversine distance to plant: {round(dist_m)} meters ({bearing}° {compass}){place_note}."
            ),
            step_rule(
                f"Proximity thresholds: <= {int(t.plant_pass_m)}m (or inside polygon) pass; "
                f"<= {int(t.plant_warn_m)}m warn; > {int(t.plant_warn_m)}m fail."
            ),
        ]

        status: Status
        if inside_poly or dist_m <= t.plant_pass_m:
            status = "pass"
            title = f"Location matches plant for {p.id}"
            summary = (
                f"Photo {p.id} is inside the registered facility geofence."
                if inside_poly
                else f"Photo {p.id} is {round(dist_m)}m from the recycler plant (within {int(t.plant_pass_m)}m boundary)."
            )
            derivation.append(step_result("Location is within registered plant perimeter."))
        elif dist_m <= t.plant_warn_m:
            status = "warn"
            title = f"Location near plant boundary for {p.id}"
            summary = f"Photo {p.id} is {round(dist_m)}m from the plant (outside {int(t.plant_pass_m)}m but within {int(t.plant_warn_m)}m)."
            derivation.append(step_result("Location slightly outside expected plant boundary."))
        else:
            status = "fail"
            dist_km_str = f"{dist_km:.1f} km {compass}{place_note}" if dist_km >= 1.0 else f"{round(dist_m)} m"
            title = f"Location mismatch for {p.id}"
            summary = f"Photo {p.id} was taken {dist_km_str} from the plant (exceeds {int(t.plant_warn_m)}m threshold)."
            derivation.append(step_result(f"Capture location is {dist_km_str} away from the registered plant."))

        results.append(
            CheckResult(
                id="geo",
                question="places_times",
                scope="item",
                evidence_ids=[p.id],
                status=status,
                title=title,
                summary=summary,
                derivation=derivation,
                data={
                    "distance_m": round(dist_m, 1),
                    "bearing_deg": bearing,
                    "compass": compass,
                    "nearest_place": place,
                    "inside_polygon": inside_poly,
                    "lat": exif.lat,
                    "lon": exif.lon,
                },
                source="deterministic",
                threshold_note=screening_note,
            )
        )

    geotagged_timed = [
        p for p in photos
        if p.exif and p.exif.lat is not None and p.exif.lon is not None and p.exif.taken_local is not None
    ]
    geotagged_timed.sort(key=lambda x: _to_utc(x.exif.taken_local))  # type: ignore[arg-type,union-attr]

    legs_data: list[dict[str, Any]] = []
    worst_leg_status: Status = "pass"
    case_derivation: list[Step] = []

    if len(geotagged_timed) < 2:
        results.append(
            CheckResult(
                id="geo",
                question="places_times",
                scope="case",
                evidence_ids=[p.id for p in geotagged_timed],
                status="info",
                title="Route velocity check",
                summary="Insufficient geotagged photos to calculate transit velocity between locations.",
                derivation=[
                    step_input(f"Identified {len(geotagged_timed)} geotagged photo(s) with timestamps."),
                    step_result("Minimum of two timestamped geotags needed for transit speed calculation."),
                ],
                data={"points": points_data, "legs": []},
                source="deterministic",
                threshold_note=screening_note,
            )
        )
        return results

    case_derivation.append(
        step_input(f"Analyzing transit trajectory across {len(geotagged_timed)} timestamped locations.")
    )

    different_device_legs = []
    for i in range(len(geotagged_timed) - 1):
        p1 = geotagged_timed[i]
        p2 = geotagged_timed[i + 1]

        if p1.exif is None or p2.exif is None:
            continue
        if p1.exif.taken_local is None or p2.exif.taken_local is None:
            continue
        if p1.exif.lat is None or p1.exif.lon is None or p2.exif.lat is None or p2.exif.lon is None:
            continue
        dt_sec = abs((_to_utc(p2.exif.taken_local) - _to_utc(p1.exif.taken_local)).total_seconds())
        dist_km = haversine_km(p1.exif.lat, p1.exif.lon, p2.exif.lat, p2.exif.lon)
        road_km = dist_km * t.road_tortuosity_factor

        d1 = _device_signature(p1.exif)
        d2 = _device_signature(p2.exif)
        distinct_devices = bool(d1 and d2 and d1 != d2)

        if dist_km * 1000.0 < t.plant_pass_m:
            speed_kmh = 0.0
            road_kmh = 0.0
            leg_status = "pass"
        else:
            effective_seconds = max(dt_sec, float(t.min_leg_seconds))
            hours = effective_seconds / 3600.0
            speed_kmh = dist_km / hours if hours > 0 else 0.0
            road_kmh = road_km / hours if hours > 0 else 0.0

            if road_kmh > t.speed_fail_kmh:
                if distinct_devices:
                    leg_status = "warn"
                    different_device_legs.append((p1.id, p2.id, d1, d2))
                else:
                    leg_status = "fail"
            elif road_kmh > t.speed_warn_kmh:
                leg_status = "warn"
            else:
                leg_status = "pass"

        leg_entry = {
            "from": p1.id,
            "to": p2.id,
            "km": round(dist_km, 2),
            "road_km": round(road_km, 2),
            "minutes": round(dt_sec / 60.0, 1),
            "kmh": round(speed_kmh, 1),
            "road_kmh": round(road_kmh, 1),
            "distinct_devices": distinct_devices,
            "devices": [d1 or "unknown", d2 or "unknown"],
            "status": leg_status,
        }
        legs_data.append(leg_entry)

        case_derivation.append(
            step_calc(
                f"Leg {p1.id} -> {p2.id}: {round(dist_km, 1)} km straight-line "
                f"({round(road_km, 1)} km est. road) in {round(dt_sec / 60.0, 1)} min -> "
                f"{round(speed_kmh, 1)} km/h min ({round(road_kmh, 1)} km/h est. road)."
            )
        )

        if leg_status == "fail" and worst_leg_status != "fail":
            worst_leg_status = "fail"
        elif leg_status == "warn" and worst_leg_status == "pass":
            worst_leg_status = "warn"

    case_derivation.append(
        step_assumption(
            f"Road distance estimated using {t.road_tortuosity_factor:.2f}x tortuosity factor; "
            "velocity failure assumes consecutive captures belong to the same device/vehicle journey."
        )
    )
    case_derivation.append(
        step_rule(
            f"Road travel velocity thresholds: <= {int(t.speed_warn_kmh)} km/h pass; "
            f"<= {int(t.speed_fail_kmh)} km/h warn; > {int(t.speed_fail_kmh)} km/h fail (capped at warn if camera models differ)."
        )
    )

    if worst_leg_status == "fail":
        failing_legs = [leg for leg in legs_data if leg["status"] == "fail"]
        f_desc = f"{failing_legs[0]['from']} to {failing_legs[0]['to']} ({failing_legs[0]['road_kmh']} km/h est. road)"
        case_title = "Implausible travel speed between photo locations"
        case_summary = f"Estimated road transit velocity of {f_desc} exceeds physical road limits (> {int(t.speed_fail_kmh)} km/h)."
        case_derivation.append(step_result("Implausible travel speed detected between consecutive captures."))
    elif worst_leg_status == "warn":
        if different_device_legs:
            a, b, dev1, dev2 = different_device_legs[0]
            case_title = "Rapid spatial separation across distinct camera models"
            case_summary = (
                f"Rapid spatial separation between captures {a} and {b} taken on different camera models "
                f"({dev1} vs {dev2}); verify whether two separate field personnel captured concurrently."
            )
            case_derivation.append(step_result(case_summary))
        else:
            case_title = "Elevated transit speed between locations"
            case_summary = f"Transit velocity between photo locations exceeds standard road speeds (> {int(t.speed_warn_kmh)} km/h)."
            case_derivation.append(step_result("Elevated transit speed observed; review road conditions."))
    else:
        case_title = "Transit timeline and locations consistent"
        case_summary = "All consecutive photo locations and timestamps are consistent with feasible transit velocities."
        case_derivation.append(step_result("Route velocity between consecutive locations is physically plausible."))

    results.append(
        CheckResult(
            id="geo",
            question="places_times",
            scope="case",
            evidence_ids=[p.id for p in geotagged_timed],
            status=worst_leg_status,
            title=case_title,
            summary=case_summary,
            derivation=case_derivation,
            data={"points": points_data, "legs": legs_data},
            source="deterministic",
            threshold_note=screening_note,
        )
    )

    return results
