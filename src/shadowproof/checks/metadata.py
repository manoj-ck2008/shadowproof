"""Metadata check: EXIF extraction and validation for photos."""

from datetime import datetime, timezone, timedelta
import logging
from pathlib import Path
from typing import Any
from PIL import Image

from shadowproof.core.models import CheckResult, Evidence, ExifInfo, Status, Step
from shadowproof.checks.common import step_input, step_calc, step_assumption, step_result
from shadowproof.checks.timezone import resolve_local_tz

logger = logging.getLogger("shadowproof.metadata")


def _normalize_gps_ref(ref: Any) -> str:
    if isinstance(ref, (bytes, bytearray)):
        ref_str = ref.decode("ascii", errors="ignore")
    else:
        ref_str = str(ref or "")
    return ref_str.replace("\x00", "").strip().upper()


def parse_gps_coord(coord_tuple: Any, ref: Any) -> float | None:
    """Convert EXIF rational coordinates (degrees, minutes, seconds) to float."""
    try:
        d = float(coord_tuple[0])
        m = float(coord_tuple[1])
        s = float(coord_tuple[2])
        dec = d + (m / 60.0) + (s / 3600.0)
        if _normalize_gps_ref(ref) in ("S", "W"):
            dec = -dec
        return round(dec, 6)
    except Exception:
        return None


def _parse_offset_tz(offset_raw: Any) -> timezone | None:
    if not offset_raw:
        return None
    off_val = str(offset_raw).replace("\x00", "").strip()
    if not off_val:
        return None
    if off_val.upper() == "Z":
        return timezone.utc
    sign = -1 if off_val.startswith("-") else 1
    parts = off_val.lstrip("+-").split(":")
    hours = int(parts[0])
    minutes = int(parts[1]) if len(parts) > 1 else 0
    return timezone(sign * timedelta(hours=hours, minutes=minutes))


def extract_exif(image_path: Path, fallback_tz: str = "Asia/Kolkata") -> ExifInfo:
    """Extract structured ExifInfo from an image file using Pillow."""
    info = ExifInfo()
    try:
        with Image.open(image_path) as img:
            ex = img.getexif()
            if not ex:
                return info

            exif_ifd = ex.get_ifd(0x8769)
            gps_ifd = ex.get_ifd(0x8825)

            software = ex.get(305)
            if software is not None:
                info.software = str(software).replace("\x00", "").strip()

            make = ex.get(271)
            if make is not None:
                info.make = str(make).replace("\x00", "").strip()

            model = ex.get(272)
            if model is not None:
                info.model = str(model).replace("\x00", "").strip()

            if gps_ifd:
                lat_raw = gps_ifd.get(2)
                lat_ref = gps_ifd.get(1, "N")
                lon_raw = gps_ifd.get(4)
                lon_ref = gps_ifd.get(3, "E")

                if lat_raw and lon_raw:
                    info.lat = parse_gps_coord(lat_raw, lat_ref)
                    info.lon = parse_gps_coord(lon_raw, lon_ref)

            mod_str = ex.get(306)
            mod_offset_raw = exif_ifd.get(0x9010)
            if mod_str:
                try:
                    dt_mod = datetime.strptime(str(mod_str).replace("\x00", "").strip(), "%Y:%m:%d %H:%M:%S")
                    mod_tz = _parse_offset_tz(mod_offset_raw)
                    if mod_tz is not None:
                        info.modified = dt_mod.replace(tzinfo=mod_tz)
                    else:
                        tz_mod, _, _ = resolve_local_tz(info.lat, info.lon, fallback_tz=fallback_tz)
                        info.modified = dt_mod.replace(tzinfo=tz_mod)
                except (ValueError, TypeError) as exc:
                    logger.debug("Skipping malformed EXIF DateTime in %s: %s", image_path, exc)

            taken_raw = exif_ifd.get(0x9003)
            taken_str = taken_raw or ex.get(306)
            offset_raw = exif_ifd.get(0x9011) if taken_raw else (exif_ifd.get(0x9010) or exif_ifd.get(0x9011))

            if taken_str:
                try:
                    dt_naive = datetime.strptime(str(taken_str).replace("\x00", "").strip(), "%Y:%m:%d %H:%M:%S")
                    src_tz = _parse_offset_tz(offset_raw)
                    if src_tz is not None:
                        info.taken_local = dt_naive.replace(tzinfo=src_tz)
                        info.tz_assumed = False
                    else:
                        tz_local, iana_name, from_gps = resolve_local_tz(
                            info.lat, info.lon, fallback_tz=fallback_tz
                        )
                        info.taken_local = dt_naive.replace(tzinfo=tz_local)
                        # Only lock tz_iana when derived from actual EXIF GPS; otherwise let
                        # downstream checks resolve from plant coordinates.
                        info.tz_iana = iana_name if from_gps else None
                        info.tz_assumed = True
                except (ValueError, TypeError) as exc:
                    logger.debug("Skipping malformed EXIF capture time in %s: %s", image_path, exc)

    except Exception as exc:
        logger.debug("EXIF extraction failed for %s: %s", image_path, exc)

    return info


def check_metadata(evidence: Evidence) -> list[CheckResult]:
    """Check metadata completeness (timestamp and GPS). Never returns fail."""
    if evidence.kind != "photo":
        return []

    exif = evidence.exif or ExifInfo()
    has_time = exif.taken_local is not None
    has_gps = exif.lat is not None and exif.lon is not None

    derivation: list[Step] = []
    derivation.append(step_input(f"Photo {evidence.id} filename: {evidence.filename}"))

    if exif.taken_local is not None:
        tz_note = "Offset tag recorded" if not exif.tz_assumed else "No offset tag; timezone assumed"
        derivation.append(
            step_calc(
                f"Capture timestamp recorded as {exif.taken_local.strftime('%Y-%m-%d %H:%M:%S')} ({tz_note})."
            )
        )
    else:
        derivation.append(step_assumption("No capture timestamp found in EXIF data."))

    if has_gps:
        derivation.append(step_calc(f"Geotag recorded: {exif.lat:.4f}, {exif.lon:.4f}."))
    else:
        derivation.append(step_assumption("No GPS coordinates recorded in EXIF data."))

    if exif.software:
        derivation.append(step_input(f"Software metadata tag: {exif.software}"))

    status: Status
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
        "make": exif.make,
        "model": exif.model,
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
