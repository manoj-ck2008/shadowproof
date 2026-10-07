"""Unit tests for perceptual hash (pHash) duplicate check and transform benchmark set."""

import io
import imagehash
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from app.checks.duplicate import compute_image_phashes, phash_distance, check_duplicates
from app.core.models import Evidence
from app.core.config import DuplicateThresholds


def create_base_test_image() -> Image.Image:
    """Create a realistic landscape scene with gradients and distinct features."""
    arr = np.zeros((480, 640, 3), dtype=np.uint8)
    for y in range(240):
        arr[y, :, 0] = int(120 + 80 * (y / 240))
        arr[y, :, 1] = int(160 + 60 * (y / 240))
        arr[y, :, 2] = 230
    for y in range(240, 480):
        arr[y, :, 0] = int(60 + 30 * ((y - 240) / 240))
        arr[y, :, 1] = int(100 + 40 * ((y - 240) / 240))
        arr[y, :, 2] = int(50 + 20 * ((y - 240) / 240))

    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)
    draw.polygon([(100, 240), (250, 80), (400, 240)], fill=(80, 90, 110))
    draw.ellipse([450, 40, 530, 120], fill=(255, 240, 150))
    return img


def test_phash_transform_test_set():
    """pHash test set per Spec Patch v1.1 section 4.

    From one base photo generate:
    - exact copy
    - 50 percent resize
    - JPEG quality 40 recompress
    - 10 percent crop
    - horizontal mirror
    - different scene

    Assert the expected class for each (same, near-duplicate, or distinct) and print observed distances.
    """
    base_img = create_base_test_image()
    h_base = str(imagehash.phash(base_img))
    hm_base = str(imagehash.phash(ImageOps.mirror(base_img)))

    def get_class_and_dist(im: Image.Image) -> tuple[int, bool, str]:
        h_cand = str(imagehash.phash(im))
        hm_cand = str(imagehash.phash(ImageOps.mirror(im)))
        dist, mirrored = phash_distance(h_base, hm_base, h_cand, hm_cand)
        if dist <= 6:
            cls = "same"
        elif dist <= 12:
            cls = "near-duplicate"
        else:
            cls = "distinct"
        return dist, mirrored, cls

    # 1. Exact copy -> same
    d_copy, m_copy, cls_copy = get_class_and_dist(base_img)
    print(f"Exact copy: dist={d_copy}, class={cls_copy}")
    assert cls_copy == "same"
    assert d_copy == 0

    # 2. 50% resize -> same
    im_resize = base_img.resize((320, 240))
    d_resize, m_resize, cls_resize = get_class_and_dist(im_resize)
    print(f"50% resize: dist={d_resize}, class={cls_resize}")
    assert cls_resize == "same"

    # 3. JPEG Q40 recompress -> same
    buf = io.BytesIO()
    base_img.save(buf, format="JPEG", quality=40)
    buf.seek(0)
    im_q40 = Image.open(buf)
    d_q40, m_q40, cls_q40 = get_class_and_dist(im_q40)
    print(f"JPEG Q40: dist={d_q40}, class={cls_q40}")
    assert cls_q40 == "same"

    # 4. 10% crop -> same or near-duplicate (<= 12)
    w, h_ = base_img.size
    im_crop = base_img.crop((int(w * 0.05), int(h_ * 0.05), int(w * 0.95), int(h_ * 0.95)))
    d_crop, m_crop, cls_crop = get_class_and_dist(im_crop)
    print(f"10% crop: dist={d_crop}, class={cls_crop}")
    assert cls_crop in ("same", "near-duplicate")
    assert d_crop <= 12

    # 5. Horizontal mirror -> same (mirror aware)
    im_mirror = ImageOps.mirror(base_img)
    d_mirror, m_mirror, cls_mirror = get_class_and_dist(im_mirror)
    print(f"Horizontal mirror: dist={d_mirror}, mirrored={m_mirror}, class={cls_mirror}")
    assert cls_mirror == "same"
    assert m_mirror is True

    # 6. Different scene -> distinct (> 20)
    diff_img = Image.new("RGB", (640, 480), color=(10, 10, 80))
    d_draw = ImageDraw.Draw(diff_img)
    d_draw.rectangle([50, 50, 590, 430], fill=(200, 100, 50))
    d_diff, m_diff, cls_diff = get_class_and_dist(diff_img)
    print(f"Different scene: dist={d_diff}, class={cls_diff}")
    assert cls_diff == "distinct"
    assert d_diff > 20


def test_pool_matching_case_a():
    # A2 matches pool photo (reused photo from prior claim)
    base_img = create_base_test_image()
    h_base = str(imagehash.phash(base_img))
    hm_base = str(imagehash.phash(ImageOps.mirror(base_img)))

    # A2 is horizontal mirror of base image
    a2_img = ImageOps.mirror(base_img)
    h_a2 = str(imagehash.phash(a2_img))
    hm_a2 = str(imagehash.phash(ImageOps.mirror(a2_img)))

    pool_entry = {
        "case_id": "seed_pool_prior_claim",
        "evidence_id": "P_ORIG",
        "phash": h_base,
        "phash_mirror": hm_base,
        "origin": "demo",
    }

    a2_ev = Evidence(
        id="A2",
        case_id="caseA",
        kind="photo",
        filename="A2.jpg",
        sha256="a2sha",
        phash=h_a2,
        phash_mirror=hm_a2,
    )

    results = check_duplicates(
        case_id="caseA",
        evidence_list=[a2_ev],
        pool_entries=[pool_entry],
        thresholds=DuplicateThresholds(),
    )

    assert len(results) == 1
    res = results[0]
    assert res.status == "fail"
    assert "A reused image needs an explanation" in res.summary
    assert res.data["pairs"][0]["mirrored"] is True
