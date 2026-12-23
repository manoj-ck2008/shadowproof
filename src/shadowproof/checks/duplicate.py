"""Duplicate check: 8-way Dihedral pHash + dHash + OpenCV ORB RANSAC verification."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import cv2
import imagehash
import numpy as np
from PIL import Image, ImageOps

from shadowproof.checks.bktree import FastHashIndex
from shadowproof.checks.common import step_calc, step_input, step_result, step_rule
from shadowproof.core.config import DuplicateThresholds
from shadowproof.core.models import CheckResult, Evidence, Step


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

DIHEDRAL_LABELS = [
    "identical",
    "rot90",
    "rot180",
    "rot270",
    "horizontal_mirror",
    "mirror_rot90",
    "vertical_mirror",
    "mirror_rot270",
]


def _dihedral_transforms(img_rgb: Image.Image) -> list[Image.Image]:
    """Generate the 8 D4 dihedral group orientations."""
    r0 = img_rgb
    r90 = img_rgb.rotate(90, expand=True)
    r180 = img_rgb.rotate(180, expand=True)
    r270 = img_rgb.rotate(270, expand=True)
    return [
        r0,
        r90,
        r180,
        r270,
        ImageOps.mirror(r0),
        ImageOps.mirror(r90),
        ImageOps.mirror(r180),
        ImageOps.mirror(r270),
    ]


def compute_dihedral_hashes(image_path: Path) -> tuple[list[str], str]:
    """Compute 8 D4 dihedral 64-bit pHashes and primary 64-bit dHash."""
    with Image.open(image_path) as img:
        img_trans = ImageOps.exif_transpose(img).convert("RGB")
        variants = _dihedral_transforms(img_trans)
        phashes = [str(imagehash.phash(v)) for v in variants]
        dhash_d0 = str(imagehash.dhash(img_trans))
        return phashes, dhash_d0


def compute_image_phashes(image_path: Path) -> tuple[str, str]:
    """Compute normal and horizontally mirrored 64-bit pHash after EXIF transposition."""
    dihedral, _ = compute_dihedral_hashes(image_path)
    return dihedral[0], dihedral[4]


def hamming_hex(h1_hex: str, h2_hex: str) -> tuple[int, str]:
    """Compute bitwise Hamming distance and 64-bit XOR diff hex between two 64-bit hex hashes."""
    i1 = int(h1_hex, 16)
    i2 = int(h2_hex, 16)
    diff = i1 ^ i2
    return diff.bit_count(), f"{diff:016x}"


def phash_distance(h1_str: str, h1_m_str: str | None, h2_str: str, h2_m_str: str | None) -> tuple[int, bool]:
    """Compute minimum Hamming distance between two images considering mirror orientations."""
    dist_direct, _ = hamming_hex(h1_str, h2_str)
    dist_mirror = dist_direct
    if h2_m_str:
        dist_mirror, _ = hamming_hex(h1_str, h2_m_str)
    elif h1_m_str:
        dist_mirror, _ = hamming_hex(h1_m_str, h2_str)

    if dist_mirror < dist_direct:
        return dist_mirror, True
    return dist_direct, False


def dihedral_distance(
    hashes_a: list[str],
    hashes_b: list[str],
) -> tuple[int, str, str]:
    """Return (min_hamming_dist, transform_label, bit_diff_hex) across D4 orientations."""
    best_dist = 65
    best_label = "identical"
    best_diff = "ffffffffffffffff"
    h_a0 = hashes_a[0]

    for idx, hb in enumerate(hashes_b):
        d, diff_hex = hamming_hex(h_a0, hb)
        if d < best_dist:
            best_dist = d
            # hashes_b[idx] transformed B back to A; invert rot90<->rot270 to describe A -> B
            inv_idx = {1: 3, 3: 1}.get(idx, idx)
            best_label = DIHEDRAL_LABELS[inv_idx] if inv_idx < len(DIHEDRAL_LABELS) else "variant"
            best_diff = diff_hex

    # Symmetric check if hashes_a has mirrored/rotated forms when hashes_b only had 1-2 hashes
    if len(hashes_b) <= 2 and len(hashes_a) > 2:
        hb0 = hashes_b[0]
        for idx, ha in enumerate(hashes_a):
            d, diff_hex = hamming_hex(ha, hb0)
            if d < best_dist:
                best_dist = d
                best_label = DIHEDRAL_LABELS[idx] if idx < len(DIHEDRAL_LABELS) else "variant"
                best_diff = diff_hex

    return best_dist, best_label, best_diff


def verify_orb_homography(
    path_a: Path,
    path_b: Path,
    nfeatures: int = 500,
    ratio: float = 0.75,
) -> dict[str, Any]:
    """Confirm geometric alignment between two images using ORB + Lowe ratio + RANSAC homography."""
    try:
        buf1 = np.fromfile(str(path_a), dtype=np.uint8)
        buf2 = np.fromfile(str(path_b), dtype=np.uint8)
        img1 = cv2.imdecode(buf1, cv2.IMREAD_GRAYSCALE) if buf1.size else None
        img2 = cv2.imdecode(buf2, cv2.IMREAD_GRAYSCALE) if buf2.size else None
    except Exception:
        return {"ran": False, "inliers": 0, "good_matches": 0, "inlier_ratio": 0.0}
    if img1 is None or img2 is None:
        return {"ran": False, "inliers": 0, "good_matches": 0, "inlier_ratio": 0.0}

    orb = cv2.ORB.create(nfeatures=nfeatures)
    kp1, des1 = orb.detectAndCompute(img1, None)
    kp2, des2 = orb.detectAndCompute(img2, None)
    if des1 is None or des2 is None or len(kp1) < 8 or len(kp2) < 8:
        return {"ran": True, "inliers": 0, "good_matches": 0, "inlier_ratio": 0.0}

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    raw_matches = bf.knnMatch(des1, des2, k=2)
    good = []
    for pair in raw_matches:
        if len(pair) == 2:
            m, n = pair
            if m.distance < ratio * n.distance:
                good.append(m)

    if len(good) < 4:
        return {"ran": True, "inliers": 0, "good_matches": len(good), "inlier_ratio": 0.0}

    src_pts = np.array([kp1[m.queryIdx].pt for m in good], dtype=np.float32).reshape(-1, 1, 2)
    dst_pts = np.array([kp2[m.trainIdx].pt for m in good], dtype=np.float32).reshape(-1, 1, 2)
    _, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
    inliers = int(mask.ravel().sum()) if mask is not None else 0
    inlier_ratio = round(inliers / float(len(good)), 3) if good else 0.0
    return {
        "ran": True,
        "inliers": inliers,
        "good_matches": len(good),
        "inlier_ratio": inlier_ratio,
    }


def _hashes_for_evidence(ev: Evidence) -> list[str]:
    if ev.dihedral_hashes:
        return ev.dihedral_hashes
    if ev.phash and ev.phash_mirror:
        return [ev.phash, ev.phash, ev.phash, ev.phash, ev.phash_mirror]
    return [ev.phash] if ev.phash else []


def _hashes_for_pool_entry(entry: dict[str, Any]) -> list[str]:
    dihedral = entry.get("dihedral_hashes")
    if dihedral and len(dihedral) == 8:
        return list(dihedral)
    p0 = entry.get("phash")
    p4 = entry.get("phash_mirror")
    if p0 and p4:
        return [p0, p0, p0, p0, p4]
    return [p0] if p0 else []


def check_duplicates(
    case_id: str,
    evidence_list: list[Evidence],
    pool_entries: list[dict[str, Any]] | None = None,
    thresholds: DuplicateThresholds | None = None,
    screening_note: str | None = None,
    path_map: dict[str, Path] | None = None,
    pool_path_map: dict[tuple[str, str], Path] | None = None,
) -> list[CheckResult]:
    """Check all photos for duplicate or near-duplicate reuse intra-case and against pool."""
    t = thresholds or DuplicateThresholds()
    photos = [e for e in evidence_list if e.kind == "photo" and e.phash is not None]
    if not photos:
        return []

    pool = pool_entries or []
    results: list[CheckResult] = []
    paths = path_map or {}
    pool_paths = pool_path_map or {}

    def _evaluate_pair(
        dist: int,
        transform: str,
        dhash_dist: int | None,
        pa: Path | None,
        pb: Path | None,
    ) -> tuple[str | None, str, dict[str, Any] | None]:
        if dist <= t.same_max_bits:
            return "fail", transform, None
        if dist <= t.gray_zone_max_bits:
            orb_info = verify_orb_homography(pa, pb) if (pa and pb and pa.exists() and pb.exists()) else None
            if orb_info and orb_info.get("ran"):
                inliers = orb_info["inliers"]
                ratio_val = orb_info["inlier_ratio"]
                if inliers >= 35 and dist <= 10:
                    return "fail", "cropped_or_reframed", orb_info
                if inliers >= t.orb_min_inliers and ratio_val >= t.orb_min_inlier_ratio:
                    return "warn", "cropped_or_reframed" if transform == "identical" else transform, orb_info
                if inliers < 10 and (dhash_dist is None or dhash_dist > 18):
                    return None, transform, orb_info
            if dist <= t.near_max_bits:
                return "warn", transform, orb_info
        return None, transform, None

    # 1. Intra-case comparisons
    for i in range(len(photos)):
        for j in range(i + 1, len(photos)):
            p1 = photos[i]
            p2 = photos[j]
            ha = _hashes_for_evidence(p1)
            hb = _hashes_for_evidence(p2)
            dist, transform, bit_diff_hex = dihedral_distance(ha, hb)
            dhash_dist = hamming_hex(p1.dhash, p2.dhash)[0] if (p1.dhash and p2.dhash) else None

            status, resolved_tf, orb_info = _evaluate_pair(
                dist, transform, dhash_dist, paths.get(p1.id), paths.get(p2.id)
            )
            if status is None:
                continue

            mirrored = "mirror" in resolved_tf
            time_gap_min = None
            if p1.exif and p1.exif.taken_local and p2.exif and p2.exif.taken_local:
                time_gap_min = round(
                    abs((_to_utc(p2.exif.taken_local) - _to_utc(p1.exif.taken_local)).total_seconds()) / 60.0, 1
                )

            pair_info = {
                "a": p1.id,
                "b": p2.id,
                "distance": dist,
                "mirrored": mirrored,
                "transform": resolved_tf,
                "bit_diff_hex": bit_diff_hex,
                "dhash_distance": dhash_dist,
                "orb": orb_info,
                "time_gap_min": time_gap_min,
                "roles": f"{p1.role or 'unspecified'} vs {p2.role or 'unspecified'}",
                "kind": "within_case",
            }

            tf_txt = f" ({resolved_tf.replace('_', ' ')})" if resolved_tf != "identical" else ""
            desc = "same image" if status == "fail" else "near-duplicate (re-exposed, cropped or re-edited)"

            extra_calc = ""
            if dhash_dist is not None:
                extra_calc += f" dHash distance: {dhash_dist} bits."
            if orb_info and orb_info.get("ran"):
                extra_calc += f" ORB RANSAC inliers: {orb_info['inliers']} (ratio {orb_info['inlier_ratio']})."

            derivation: list[Step] = [
                step_input(f"Compared photo {p1.id} against photo {p2.id} in claim {case_id}."),
                step_calc(f"Dihedral pHash Hamming distance: {dist} bits{tf_txt}.{extra_calc}"),
                step_rule(
                    f"Threshold: <= {t.same_max_bits} bits indicates same image; "
                    f"<= {t.near_max_bits} bits indicates near-duplicate (ORB verified up to {t.gray_zone_max_bits} bits)."
                ),
                step_result(f"Identified as {desc} within current claim."),
            ]

            results.append(
                CheckResult(
                    id="duplicate",
                    question="images",
                    scope="case",
                    evidence_ids=[p1.id, p2.id],
                    status=status,  # type: ignore[arg-type]
                    title=f"Image match within claim: {p1.id} and {p2.id}",
                    summary=f"Photos {p1.id} and {p2.id} are {desc} (pHash distance {dist} bits{tf_txt}).",
                    derivation=derivation,
                    data={"pairs": [pair_info]},
                    source="deterministic",
                    threshold_note=screening_note,
                )
            )

    # 2. Fast indexed comparison against historical pool
    pool_idx = FastHashIndex()
    pool_items: list[tuple[int, tuple[dict[str, Any], int]]] = []
    for entry in pool:
        if entry.get("case_id") == case_id:
            continue
        for tf_i, hx in enumerate(_hashes_for_pool_entry(entry)):
            try:
                pool_items.append((int(hx, 16), (entry, tf_i)))
            except ValueError:
                pass
    pool_idx.add_many(pool_items)

    for p in photos:
        ha = _hashes_for_evidence(p)
        if not ha:
            continue
        # Query all available dihedral orientations so legacy single-hash pool entries match rotated/mirrored claims.
        raw_hits: list[tuple[int, tuple[dict[str, Any], int]]] = []
        seen_q: set[int] = set()
        for qh in ha:
            try:
                q_int = int(qh, 16)
            except ValueError:
                continue
            if q_int in seen_q:
                continue
            seen_q.add(q_int)
            raw_hits.extend(pool_idx.query(q_int, t.gray_zone_max_bits))

        # Group best match per (pool_case_id, pool_evidence_id)
        best_by_entry: dict[tuple[str, str], tuple[int, int, dict[str, Any]]] = {}
        for d, (entry, tf_i) in raw_hits:
            k = (str(entry.get("case_id", "prior_claim")), str(entry.get("evidence_id", "historical")))
            prev = best_by_entry.get(k)
            if prev is None or d < prev[0]:
                best_by_entry[k] = (d, tf_i, entry)

        for (other_case_id, other_ev_id), (dist, tf_i, entry) in best_by_entry.items():
            entry_hashes = _hashes_for_pool_entry(entry)
            dist2, transform, bit_diff_hex = dihedral_distance(ha, entry_hashes)
            dhash_dist = hamming_hex(p.dhash, entry["dhash"])[0] if (p.dhash and entry.get("dhash")) else None
            pool_img_path = pool_paths.get((other_case_id, other_ev_id))
            status, resolved_tf, orb_info = _evaluate_pair(
                dist2, transform, dhash_dist, paths.get(p.id), pool_img_path
            )
            if status is None:
                continue

            mirrored = "mirror" in resolved_tf
            tf_txt = " (horizontally mirrored)" if resolved_tf == "horizontal_mirror" else (
                f" ({resolved_tf.replace('_', ' ')})" if resolved_tf != "identical" else ""
            )

            pair_info = {
                "a": p.id,
                "b": f"{other_case_id}:{other_ev_id}",
                "distance": dist2,
                "mirrored": mirrored,
                "transform": resolved_tf,
                "bit_diff_hex": bit_diff_hex,
                "dhash_distance": dhash_dist,
                "orb": orb_info,
                "time_gap_min": None,
                "roles": f"{p.role or 'unspecified'} vs prior",
                "kind": "prior_claim",
            }

            extra_pool_calc = ""
            if dhash_dist is not None:
                extra_pool_calc += f" dHash distance: {dhash_dist} bits."
            if orb_info and orb_info.get("ran"):
                extra_pool_calc += f" ORB RANSAC inliers: {orb_info['inliers']} (ratio {orb_info['inlier_ratio']})."

            derivation = [
                step_input(f"Compared photo {p.id} against historical evidence {other_ev_id} from claim {other_case_id}."),
                step_calc(f"Dihedral pHash Hamming distance: {dist2} bits{tf_txt}.{extra_pool_calc}"),
                step_rule(f"Hamming distance <= {t.same_max_bits} bits matches image across claims."),
                step_result(f"Image matches photo {other_ev_id} from earlier claim {other_case_id}. A reused image needs an explanation."),
            ]

            results.append(
                CheckResult(
                    id="duplicate",
                    question="images",
                    scope="case",
                    evidence_ids=[p.id],
                    status=status,  # type: ignore[arg-type]
                    title=f"Image reuse detected: {p.id} matches prior claim",
                    summary=f"Image matches photo {other_ev_id} from earlier claim {other_case_id}. A reused image needs an explanation.",
                    derivation=derivation,
                    data={"pairs": [pair_info]},
                    source="deterministic",
                    threshold_note=screening_note,
                )
            )

    if not results:
        derivation = [
            step_calc(f"Computed 8-way dihedral perceptual hashes for {len(photos)} photos."),
            step_calc(f"Evaluated pairwise combinations and {len(pool)} historical pool entries."),
            step_rule(f"Minimum difference threshold for distinct images is > {t.near_max_bits} bits."),
            step_result("No matching or reused images identified."),
        ]
        results.append(
            CheckResult(
                id="duplicate",
                question="images",
                scope="case",
                evidence_ids=[p.id for p in photos],
                status="pass",
                title="No image reuse detected",
                summary="All photos appear original and distinct within this claim and against historical pool records.",
                derivation=derivation,
                data={"pairs": []},
                source="deterministic",
                threshold_note=screening_note,
            )
        )

    return results
