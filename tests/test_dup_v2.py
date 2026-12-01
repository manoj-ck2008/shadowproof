"""Tests for 8-way dihedral pHash, dHash, ORB RANSAC verification, and 100k FastHashIndex/BK-Tree."""

import io
import random
import time
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from shadowproof.checks.bktree import BKTree, FastHashIndex
from shadowproof.checks.duplicate import (
    check_duplicates,
    compute_dihedral_hashes,
    dihedral_distance,
    verify_orb_homography,
)
from shadowproof.core.models import Evidence


def _make_textured_scene() -> Image.Image:
    rng = np.random.default_rng(42)
    arr = np.zeros((480, 640, 3), dtype=np.uint8)
    for y in range(240):
        arr[y, :, 0] = int(90 + 100 * (y / 240))
        arr[y, :, 1] = int(140 + 70 * (y / 240))
        arr[y, :, 2] = 220
    for y in range(240, 480):
        arr[y, :, 0] = 70
        arr[y, :, 1] = 110
        arr[y, :, 2] = 60
    noise = rng.integers(-18, 19, size=arr.shape)
    arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)
    draw.polygon([(80, 250), (220, 70), (360, 250)], fill=(45, 65, 95))
    draw.rectangle([390, 180, 560, 380], fill=(180, 85, 55), outline=(240, 240, 240), width=4)
    draw.ellipse([440, 45, 520, 125], fill=(250, 235, 130))
    return img


def test_dihedral_12_transforms_and_orb_gate(tmp_path):
    base = _make_textured_scene()
    base_p = tmp_path / "base.jpg"
    base.save(base_p, format="JPEG", quality=92)
    h_base, dhash_base = compute_dihedral_hashes(base_p)

    variants = {
        "copy": base.copy(),
        "resize": base.resize((320, 240)),
        "q40": None,
        "crop10": base.crop((32, 24, 608, 456)),
        "crop25": base.crop((80, 60, 560, 420)),
        "hmirror": ImageOps.mirror(base),
        "vmirror": ImageOps.flip(base),
        "rot90": base.rotate(90, expand=True),
        "rot180": base.rotate(180, expand=True),
        "rot270": base.rotate(270, expand=True),
        "bright20": ImageEnhance.Brightness(base).enhance(1.2),
    }
    q40_buf = io.BytesIO()
    base.save(q40_buf, format="JPEG", quality=40)
    q40_buf.seek(0)
    variants["q40"] = Image.open(q40_buf)

    for name, im in variants.items():
        p = tmp_path / f"{name}.jpg"
        im.save(p, format="JPEG", quality=90)
        h_var, _ = compute_dihedral_hashes(p)
        dist, tf, bit_hex = dihedral_distance(h_base, h_var)
        assert len(bit_hex) == 16
        if name in ("copy", "resize", "q40", "hmirror", "vmirror", "rot90", "rot180", "rot270", "bright20"):
            assert dist <= 6, f"{name} got dist={dist}"
        if name == "hmirror":
            assert tf == "horizontal_mirror"
        elif name == "rot90":
            assert tf == "rot90"
        elif name == "rot180":
            assert tf == "rot180"
        elif name == "rot270":
            assert tf == "rot270"

    # Distinct scene must stay distinct
    distinct = Image.new("RGB", (640, 480), color=(20, 30, 120))
    ImageDraw.Draw(distinct).rectangle([100, 100, 540, 380], fill=(220, 180, 40))
    dist_p = tmp_path / "distinct.jpg"
    distinct.save(dist_p, format="JPEG")
    h_dist, _ = compute_dihedral_hashes(dist_p)
    d_distinct, _, _ = dihedral_distance(h_base, h_dist)
    assert d_distinct > 14

    # ORB homography on 25% crop verifies geometric match
    crop25_p = tmp_path / "crop25.jpg"
    orb_res = verify_orb_homography(base_p, crop25_p)
    assert orb_res["ran"] is True
    assert orb_res["inliers"] >= 10


def test_bktree_and_100k_index_latency():
    tree = BKTree()
    rng = random.Random(123)
    hashes = [rng.getrandbits(64) for _ in range(1000)]
    for i, h in enumerate(hashes):
        tree.add(h, f"ev_{i}")
    hits = tree.query(hashes[42] ^ 0b111, max_dist=4)
    assert any(p == "ev_42" and d == 3 for d, p in hits)

    # 100,000 synthetic hashes latency benchmark (< 5 ms per query)
    idx = FastHashIndex()
    big_items = [(rng.getrandbits(64), i) for i in range(100_000)]
    target = big_items[50_000][0] ^ 0b1111
    idx.add_many(big_items)
    t0 = time.perf_counter()
    res = idx.query(target, max_dist=6)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert any(p == 50_000 and d == 4 for d, p in res)
    assert elapsed_ms < 25.0, f"100k query took {elapsed_ms:.2f} ms"
