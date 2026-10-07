"""Duplicate check: Perceptual hashing (pHash) intra-case and against historical pool."""

from pathlib import Path
from typing import Any
import imagehash
from PIL import Image, ImageOps

from app.core.models import CheckResult, Evidence, Step
from app.core.config import DuplicateThresholds
from app.checks.common import step_input, step_calc, step_rule, step_result


def compute_image_phashes(image_path: Path) -> tuple[str, str]:
    """Compute normal and horizontally mirrored 64-bit pHash after EXIF transposition."""
    with Image.open(image_path) as img:
        img_trans = ImageOps.exif_transpose(img).convert("RGB")
        h_normal = str(imagehash.phash(img_trans))
        h_mirror = str(imagehash.phash(ImageOps.mirror(img_trans)))
        return h_normal, h_mirror


def phash_distance(h1_str: str, h1_m_str: str | None, h2_str: str, h2_m_str: str | None) -> tuple[int, bool]:
    """Compute minimum Hamming distance between two images considering mirror orientations."""
    h1 = imagehash.hex_to_hash(h1_str)
    h2 = imagehash.hex_to_hash(h2_str)
    dist_direct = int(h1 - h2)

    dist_mirror = dist_direct
    if h2_m_str:
        h2_m = imagehash.hex_to_hash(h2_m_str)
        dist_mirror = int(h1 - h2_m)
    elif h1_m_str:
        h1_m = imagehash.hex_to_hash(h1_m_str)
        dist_mirror = int(h1_m - h2)

    if dist_mirror < dist_direct:
        return dist_mirror, True
    return dist_direct, False


def check_duplicates(
    case_id: str,
    evidence_list: list[Evidence],
    pool_entries: list[dict[str, Any]] | None = None,
    thresholds: DuplicateThresholds | None = None,
    screening_note: str | None = None,
) -> list[CheckResult]:
    """Check all photos for duplicate or near-duplicate reuse intra-case and against seed pool."""
    t = thresholds or DuplicateThresholds()
    photos = [e for e in evidence_list if e.kind == "photo" and e.phash is not None]
    if not photos:
        return []

    pool = pool_entries or []
    results: list[CheckResult] = []
    matched_pairs: list[dict[str, Any]] = []

    # 1. Intra-case comparisons
    for i in range(len(photos)):
        for j in range(i + 1, len(photos)):
            p1 = photos[i]
            p2 = photos[j]
            dist, mirrored = phash_distance(p1.phash, p1.phash_mirror, p2.phash, p2.phash_mirror)

            time_gap_min = None
            if p1.exif and p1.exif.taken_local and p2.exif and p2.exif.taken_local:
                time_gap_min = round(abs((p2.exif.taken_local - p1.exif.taken_local).total_seconds()) / 60.0, 1)

            pair_info = {
                "a": p1.id,
                "b": p2.id,
                "distance": dist,
                "mirrored": mirrored,
                "time_gap_min": time_gap_min,
                "roles": f"{p1.role or 'unspecified'} vs {p2.role or 'unspecified'}",
                "kind": "within_case",
            }

            if dist <= t.near_max_bits:
                matched_pairs.append(pair_info)
                status = "fail" if dist <= t.same_max_bits else "warn"
                mirror_txt = " (horizontally mirrored)" if mirrored else ""
                desc = "same image" if status == "fail" else "near-duplicate (re-exposed, cropped or re-edited)"

                derivation: list[Step] = [
                    step_input(f"Compared photo {p1.id} against photo {p2.id} in claim {case_id}."),
                    step_calc(f"Perceptual hash Hamming distance: {dist} bits{mirror_txt}."),
                    step_rule(
                        f"Threshold: <= {t.same_max_bits} bits indicates same image; "
                        f"<= {t.near_max_bits} bits indicates near-duplicate."
                    ),
                    step_result(f"Identified as {desc} within current claim."),
                ]

                results.append(
                    CheckResult(
                        id="duplicate",
                        question="images",
                        scope="case",
                        evidence_ids=[p1.id, p2.id],
                        status=status,
                        title=f"Image match within claim: {p1.id} and {p2.id}",
                        summary=f"Photos {p1.id} and {p2.id} are {desc} (pHash distance {dist} bits{mirror_txt}).",
                        derivation=derivation,
                        data={"pairs": [pair_info]},
                        source="deterministic",
                        threshold_note=screening_note,
                    )
                )

    # 2. Comparison against historical pool
    for p in photos:
        for entry in pool:
            # Never compare a case with its own case_id
            if entry.get("case_id") == case_id:
                continue

            entry_phash = entry.get("phash")
            entry_phash_m = entry.get("phash_mirror")
            if not entry_phash:
                continue

            dist, mirrored = phash_distance(p.phash, p.phash_mirror, entry_phash, entry_phash_m)
            other_ev_id = entry.get("evidence_id", "historical")
            other_case_id = entry.get("case_id", "prior_claim")

            pair_info = {
                "a": p.id,
                "b": f"{other_case_id}:{other_ev_id}",
                "distance": dist,
                "mirrored": mirrored,
                "time_gap_min": None,
                "roles": f"{p.role or 'unspecified'} vs prior",
                "kind": "prior_claim",
            }

            if dist <= t.near_max_bits:
                matched_pairs.append(pair_info)
                status = "fail" if dist <= t.same_max_bits else "warn"
                mirror_txt = " (horizontally mirrored)" if mirrored else ""

                derivation = [
                    step_input(f"Compared photo {p.id} against historical evidence {other_ev_id} from claim {other_case_id}."),
                    step_calc(f"Perceptual hash Hamming distance: {dist} bits{mirror_txt}."),
                    step_rule(f"Hamming distance <= {t.same_max_bits} bits matches image across claims."),
                    step_result(f"Image matches photo {other_ev_id} from earlier claim {other_case_id}. A reused image needs an explanation."),
                ]

                results.append(
                    CheckResult(
                        id="duplicate",
                        question="images",
                        scope="case",
                        evidence_ids=[p.id],
                        status=status,
                        title=f"Image reuse detected: {p.id} matches prior claim",
                        summary=f"Image matches photo {other_ev_id} from earlier claim {other_case_id}. A reused image needs an explanation.",
                        derivation=derivation,
                        data={"pairs": [pair_info]},
                        source="deterministic",
                        threshold_note=screening_note,
                    )
                )

    # 3. If no matches, return single case-level pass
    if not results:
        derivation = [
            step_calc(f"Computed perceptual hashes for {len(photos)} photos."),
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
