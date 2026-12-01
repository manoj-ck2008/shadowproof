"""Forensic checks package (all 12 deterministic checks)."""

from shadowproof.checks.bktree import BKTree, FastHashIndex, hamming_u64
from shadowproof.checks.capacity import check_capacity
from shadowproof.checks.continuity import check_continuity, normalize_indian_plate, normalize_slip_no
from shadowproof.checks.duplicate import (
    check_duplicates,
    compute_dihedral_hashes,
    compute_image_phashes,
    dihedral_distance,
    phash_distance,
    verify_orb_homography,
)
from shadowproof.checks.editing import check_editing
from shadowproof.checks.energy_balance import check_energy_balance
from shadowproof.checks.geo import check_geo, compute_bearing_deg, haversine_km, point_in_polygon
from shadowproof.checks.geocoder import nearest_place
from shadowproof.checks.metadata import check_metadata, extract_exif
from shadowproof.checks.provenance import check_provenance
from shadowproof.checks.shadow_caliper import evaluate_shadow_caliper
from shadowproof.checks.slips import check_slip_math
from shadowproof.checks.sun_scene import check_sun_scene, compute_sun_curve, decide_sun_scene, strong_daylight
from shadowproof.checks.timezone import resolve_local_tz
from shadowproof.checks.tonnage_match import check_tonnage_match
from shadowproof.checks.weather_scene import check_weather_scene

__all__ = [
    "BKTree",
    "FastHashIndex",
    "check_capacity",
    "check_continuity",
    "check_duplicates",
    "check_editing",
    "check_energy_balance",
    "check_geo",
    "check_metadata",
    "check_provenance",
    "check_slip_math",
    "check_sun_scene",
    "check_tonnage_match",
    "check_weather_scene",
    "compute_bearing_deg",
    "compute_dihedral_hashes",
    "compute_image_phashes",
    "compute_sun_curve",
    "decide_sun_scene",
    "dihedral_distance",
    "evaluate_shadow_caliper",
    "extract_exif",
    "hamming_u64",
    "haversine_km",
    "nearest_place",
    "normalize_indian_plate",
    "normalize_slip_no",
    "phash_distance",
    "point_in_polygon",
    "resolve_local_tz",
    "strong_daylight",
    "verify_orb_homography",
]
