"""Pure-ReportLab vector charts for Publication PDF v2 dossiers."""

import math
from typing import Any

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors


def build_solar_curve_drawing(sun_res: dict[str, Any], width: float = 520, height: float = 130) -> Drawing | None:
    """Render a vector diurnal solar elevation chart with full 24h fallback for night captures."""
    data = sun_res.get("data") or {}
    curve = data.get("sun_curve") or []
    cap_min = float(data.get("capture_minutes", 720))
    use_full_day = cap_min < 240.0 or cap_min > 1260.0
    min_m, max_m = (0.0, 1440.0) if use_full_day else (240.0, 1260.0)
    visible = [
        pt for pt in curve if isinstance(pt, (list, tuple)) and len(pt) >= 2 and min_m <= pt[0] <= max_m
    ]
    if not visible:
        return None

    d = Drawing(width, height)
    pad_l, pad_r, pad_t, pad_b = 34.0, 14.0, 14.0, 22.0
    iw = width - pad_l - pad_r
    ih = height - pad_t - pad_b

    def x_px(mins: float) -> float:
        m = max(min_m, min(max_m, float(mins)))
        return pad_l + ((m - min_m) / (max_m - min_m)) * iw

    def y_px(elev: float) -> float:
        e = max(-60.0 if use_full_day else -25.0, min(90.0, float(elev)))
        lo = -60.0 if use_full_day else -25.0
        return pad_t + ((e - lo) / (90.0 - lo)) * ih

    d.add(Rect(pad_l, pad_t, iw, ih, fillColor=colors.HexColor("#f8fafc"), strokeColor=colors.HexColor("#cbd5e1"), strokeWidth=0.6))

    y0 = y_px(0.0)
    y_tw = y_px(-6.0)
    d.add(Rect(pad_l, pad_t, iw, max(0.0, y_tw - pad_t), fillColor=colors.HexColor("#e2e8f0"), strokeWidth=0))
    d.add(Rect(pad_l, y_tw, iw, max(0.0, y0 - y_tw), fillColor=colors.HexColor("#fef3c7"), strokeWidth=0))
    d.add(Line(pad_l, y0, width - pad_r, y0, strokeColor=colors.HexColor("#94a3b8"), strokeWidth=0.6, strokeDashArray=[3, 2]))

    ticks = (0, 240, 480, 720, 960, 1200, 1440) if use_full_day else (360, 540, 720, 900, 1080, 1200)
    for tick_m in ticks:
        tx = x_px(tick_m)
        d.add(Line(tx, pad_t, tx, pad_t + ih, strokeColor=colors.HexColor("#e2e8f0"), strokeWidth=0.5))
        lbl_h = 24 if tick_m == 1440 else tick_m // 60
        d.add(String(tx - 10, 6, f"{lbl_h:02d}:00", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#64748b")))

    d.add(String(6, y0 - 2, "0 deg", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#64748b")))
    d.add(String(6, y_px(45.0) - 2, "45 deg", fontName="Helvetica", fontSize=6.5, fillColor=colors.HexColor("#64748b")))

    flat_pts: list[float] = []
    for pt in visible:
        flat_pts.extend([x_px(pt[0]), y_px(pt[1])])
    d.add(PolyLine(flat_pts, strokeColor=colors.HexColor("#d97706"), strokeWidth=1.8))

    cap_elev = float(data.get("capture_elev", 0.0))
    cx = x_px(cap_min)
    cy = y_px(cap_elev)
    dot_col = colors.HexColor("#dc2626") if cap_elev < 0 else colors.HexColor("#2563eb")
    d.add(Line(cx, pad_t, cx, pad_t + ih, strokeColor=dot_col, strokeWidth=0.9, strokeDashArray=[2, 2]))
    d.add(Circle(cx, cy, 4.0, fillColor=dot_col, strokeColor=colors.white, strokeWidth=1.0))

    ev_ids = ", ".join(sun_res.get("evidence_ids") or [])
    az = data.get("capture_azimuth_deg")
    az_txt = f" | Az {az:.1f} deg" if isinstance(az, (int, float)) else ""
    label = f"Solar Geometry ({ev_ids}): Elev {cap_elev:.1f} deg{az_txt}"
    d.add(String(pad_l + 4, height - 10, label[:88], fontName="Helvetica-Bold", fontSize=7.5, fillColor=colors.HexColor("#0f172a")))
    return d


def build_geo_radar_drawing(
    case_info: dict[str, Any],
    geo_res: dict[str, Any],
    width: float = 520,
    height: float = 140,
    plant_pass_m: float = 150.0,
    plant_warn_m: float = 500.0,
) -> Drawing | None:
    """Render an offline cosine-corrected vector coordinate diagram linking plant pin and geotagged photos."""
    data = geo_res.get("data") or {}
    points = data.get("points") or []
    legs = data.get("legs") or []
    plant_lat = case_info.get("plant_lat")
    plant_lon = case_info.get("plant_lon")
    if plant_lat is None or plant_lon is None or not points:
        return None

    cos_lat = max(0.15, math.cos(math.radians(float(plant_lat))))
    all_lats = [float(plant_lat)] + [float(p["lat"]) for p in points]
    all_lons = [float(plant_lon)] + [float(p["lon"]) for p in points]
    min_lat, max_lat = min(all_lats), max(all_lats)
    min_lon, max_lon = min(all_lons), max(all_lons)
    lat_span = max(0.005, max_lat - min_lat)
    lon_span = max(0.005, (max_lon - min_lon) * cos_lat)

    pad = 24.0
    iw = width - pad * 2
    ih = height - pad * 2

    def project(lat: float, lon: float) -> tuple[float, float]:
        x = pad + (((lon - min_lon) * cos_lat) / lon_span) * iw
        y = pad + ((lat - min_lat) / lat_span) * ih
        return x, y

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.HexColor("#f8fafc"), strokeColor=colors.HexColor("#cbd5e1"), strokeWidth=0.6))

    pt_coords: dict[str, tuple[float, float]] = {}
    for p in points:
        pt_coords[str(p.get("evidence_id", ""))] = project(float(p["lat"]), float(p["lon"]))

    for leg in legs:
        a = pt_coords.get(str(leg.get("from", "")))
        b = pt_coords.get(str(leg.get("to", "")))
        if not a or not b:
            continue
        st = leg.get("status")
        if st == "fail":
            col = colors.HexColor("#dc2626")
        elif st == "warn":
            col = colors.HexColor("#d97706")
        else:
            col = colors.HexColor("#16a34a")
        d.add(Line(a[0], a[1], b[0], b[1], strokeColor=col, strokeWidth=1.4, strokeDashArray=[3, 2]))
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        spd = leg.get("road_kmh", leg.get("kmh", 0))
        d.add(String(mx - 24, my + 4, f"{leg.get('km', 0)} km ({spd} km/h)", fontName="Helvetica", fontSize=6.5, fillColor=col))

    px, py = project(float(plant_lat), float(plant_lon))
    d.add(Rect(px - 4, py - 4, 8, 8, fillColor=colors.HexColor("#2563eb"), strokeColor=colors.white, strokeWidth=0.8))
    d.add(String(px + 7, py - 2, "Registered Plant", fontName="Helvetica-Bold", fontSize=7, fillColor=colors.HexColor("#1d4ed8")))

    for p in points:
        eid = str(p.get("evidence_id", ""))
        ex, ey = pt_coords[eid]
        dist_m = float(p.get("distance_m") or 0.0)
        inside = bool(p.get("inside_polygon"))
        if not inside and dist_m > plant_warn_m:
            col = colors.HexColor("#dc2626")
        elif not inside and dist_m > plant_pass_m:
            col = colors.HexColor("#d97706")
        else:
            col = colors.HexColor("#16a34a")
        d.add(Circle(ex, ey, 4.0, fillColor=col, strokeColor=colors.white, strokeWidth=0.8))
        place = p.get("nearest_place")
        lbl = f"{eid} ({place})" if place else eid
        d.add(String(ex + 6, ey + 2, lbl[:32], fontName="Helvetica", fontSize=6.8, fillColor=colors.HexColor("#0f172a")))

    d.add(String(8, height - 11, "Geospatial Proximity & Transit Vector Diagram", fontName="Helvetica-Bold", fontSize=7.5, fillColor=colors.HexColor("#0f172a")))
    return d
