#!/usr/bin/env python3
"""Calibrate and report perceptual hash (pHash) distances across standard image transforms."""

import io
from pathlib import Path
import sys

import imagehash
from PIL import Image, ImageDraw, ImageOps

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR / "backend"))

from shadowproof.checks.duplicate import phash_distance
from shadowproof.core.config import load_thresholds


def calibrate_image(base_img: Image.Image) -> None:
    t = load_thresholds().duplicate

    h_base = str(imagehash.phash(base_img))
    hm_base = str(imagehash.phash(ImageOps.mirror(base_img)))

    def eval_transform(name: str, im: Image.Image, expected_cls: str) -> None:
        h_cand = str(imagehash.phash(im))
        hm_cand = str(imagehash.phash(ImageOps.mirror(im)))
        dist, mirrored = phash_distance(h_base, hm_base, h_cand, hm_cand)

        if dist <= t.same_max_bits:
            observed_cls = "same"
        elif dist <= t.near_max_bits:
            observed_cls = "near-duplicate"
        else:
            observed_cls = "distinct"

        status_flag = "PASS" if observed_cls == expected_cls else "FAIL"
        print(f"[{status_flag}] {name:<22}: dist={dist:>2} bits (mirrored={mirrored}) -> {observed_cls} (expected: {expected_cls})")

    print(f"pHash Calibration (same <= {t.same_max_bits}, near-duplicate <= {t.near_max_bits}):")
    print("-" * 65)

    # 1. Exact copy
    eval_transform("Exact Copy", base_img, "same")

    # 2. 50% resize
    eval_transform("50% Resize", base_img.resize((320, 240)), "same")

    # 3. JPEG Quality 40
    buf = io.BytesIO()
    base_img.save(buf, format="JPEG", quality=40)
    buf.seek(0)
    eval_transform("JPEG Quality 40", Image.open(buf), "same")

    # 4. 10% Crop
    w, h = base_img.size
    crop_im = base_img.crop((int(w * 0.05), int(h * 0.05), int(w * 0.95), int(h * 0.95)))
    eval_transform("10% Crop", crop_im, "same")

    # 5. Horizontal Mirror
    eval_transform("Horizontal Mirror", ImageOps.mirror(base_img), "same")

    # 6. Distinct scene
    diff_img = Image.new("RGB", (640, 480), color=(20, 20, 80))
    d = ImageDraw.Draw(diff_img)
    d.rectangle([100, 100, 540, 380], fill=(220, 80, 20))
    eval_transform("Distinct Scene", diff_img, "distinct")


def main() -> None:
    from tests.test_dup import create_base_test_image
    img = create_base_test_image()
    calibrate_image(img)


if __name__ == "__main__":
    main()
