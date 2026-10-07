"""Metadata check: EXIF extraction and validation for photos."""

from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from PIL import Image, ExifTags

from app.core.models import CheckResult, Evidence, ExifInfo, Step
from app.checks.common import IST, step_input, step_calc, step_assumption, step_result


def parse_gps_coord(coord_tuple: Any, ref: str) -> float | None:
    """Convert EXIF rational coordinates (degrees, minutes, seconds) to float."""
    try:
        d = float(coord_tuple[0])
        m = float(coord_tuple[1])
        s = float(coord_tuple[2])
        dec = d + (m / 60.0) + (s / 3600.0)
        if ref in ("S", "W"):
            dec = -dec
        return round(dec, 6)
    except Exception:
        return None


def extract_exif(image_path: Path) -> ExifInfo:
    """Extract structured ExifInfo from an image file using Pillow."""
    info = ExifInfo()
    try:
        with Image.open(image_path) as img:
            ex = img.getexif()
            if not ex:
                return info

            # 0x8769 is Exif IFD
            exif_ifd = ex.get_ifd(0x8769)
            # 0x8825 is GPS IFD
            gps_ifd = ex.get_ifd(0x8825)

            # Software (305), Modified (306), Make (271), Model (272)
            software = ex.get(305)
            if software is not None:
                info.software = str(software).strip()

            make = ex.get(271)
            if make is not None:
                info.make = str(make).strip()

            model = ex.get(272)
            if model is not None:
                info.model = str(model).strip()

            mod_str = ex.get(306)
            if mod_str:
                try:
                    # format: YYYY:MM:DD HH:MM:SS
                    dt_mod = datetime.strptime(str(mod_str).strip(), "%Y:%m:%d %H:%M:%S")
                    info.modified = dt_mod.replace(tzinfo=IST)
                except Exception:
                    pass

            # DateTimeOriginal (0x9003)
            taken_str = exif_ifd.get(0x9003) or ex.get(306)
            offset_str = exif_ifd.get(0x9011)  # OffsetTimeOriginal e.g. "+05:30"

            if taken_str:
                try:
                    dt_naive = datetime.strptime(str(taken_str).strip(), "%Y:%m:%d %H:%M:%S")
                    if offset_str and str(offset_str).strip():
                        # Parse offset
                        off_val = str(offset_str).strip()
                        sign = -1 if off_val.startswith("-") else 1
                        parts = off_val.lstrip("+-").split(":")
                        hours = int(parts[0])
                        minutes = int(parts[1]) if len(parts) > 1 else 0
                        src_tz = timezone(sign * timedelta(hours=hours, minutes=minutes))
                        dt_aware = dt_naive.replace(tzinfo=src_tz)
                        info.taken_local = dt_aware.astimezone(IST)
                        info.tz_assumed = False
                    else:
                        info.taken_local = dt_naive.replace(tzinfo=IST)
                        info.tz_assumed = True
                except Exception:
                    pass

            # GPS
            if gps_ifd:
                lat_raw = gps_ifd.get(2)
                lat_ref = gps_ifd.get(1, "N")
                lon_raw = gps_ifd.get(4)
                lon_ref = gps_ifd.get(3, "E")

                if lat_raw and lon_raw:
                    info.lat = parse_gps_coord(lat_raw, lat_ref)
                    info.lon = parse_gps_coord(lon_raw, lon_ref)

    except Exception:
        pass

    return info


def check_metadata(evidence: Evidence) -> list[CheckResult]:
    """Check metadata completeness (timestamp and GPS). Never returns fail."""
    if evidence.kind != "photo":
        return []

    exif = evidence.exif or ExifInfo()
    has_time = exif.taken_local is not None
    has_gps = exif.lat is not None and exif.lon is not None

    derivation: list[Step] = []
    derivation.append(
        step_input(
            f"Photo {evidence.id} filename: {evidence.filename}"
        )
    )

    if has_time:
        tz_note = "Offset tag recorded" if not exif.tz_assumed else "No offset tag; IST assumed"
        derivation.append(
            step_calc(
                f"Capture timestamp recorded as {exif.taken_local.strftime('%Y-%m-%d %H:%M:%S')} IST ({tz_note})."
            )
        )
    else:
        derivation.append(step_assumption("No capture timestamp found in EXIF data."))

    if has_gps:
        derivation.append(
            step_calc(
                f"Geotag recorded: {exif.lat:.4f}, {exif.lon:.4f}."
            )
        )
    else:
        derivation.append(step_assumption("No GPS coordinates recorded in EXIF data."))

    if exif.software:
        derivation.append(step_input(f"Software metadata tag: {exif.software}"))

    if has_time and has_gps:
        status = "pass"
        title = f"Metadata present for {evidence.id}"
        summary = f"Photo {evidence.id} contains valid capture timestamp and GPS coordinates."
        derivation.append(step_result("Both capture time and GPS location are recorded."))
    else:
        status = "warn"
        title = f"Incomplete metadata for {evidence.id}"
        missing = []
        if not has_time:
            missing.append("timestamp")
        if not has_gps:
            missing.append("GPS coordinates")
        summary = f"Photo {evidence.id} is missing {' and '.join(missing)} in metadata."
        derivation.append(step_result(f"Evidence lacks {' and '.join(missing)}; further physical verification recommended."))

    data = {
        "taken_local": exif.taken_local.isoformat() if exif.taken_local else None,
        "tz_assumed": exif.tz_assumed,
        "lat": exif.lat,
        "lon": exif.lon,
        "software": exif.software,
        "modified": exif.modified.isoformat() if exif.modified else None,
    }

    return [
        CheckResult(
            id="metadata",
            question="light",
            scope="item",
            evidence_ids=[evidence.id],
            status=status,
            title=title,
            summary=summary,
            derivation=derivation,
            data=data,
            source="deterministic",
        )
    ]
