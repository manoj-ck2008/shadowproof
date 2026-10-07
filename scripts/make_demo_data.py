#!/usr/bin/env python3
"""Generate synthetic demo cases, sidecars, pool seed, and assert all forensic invariants.

Fulfills Spec Patch v1.1 section 4 requirements.
Exits non-zero on any invariant assertion failure.
"""

from datetime import datetime, timezone, timedelta
import io
import json
import os
from pathlib import Path
import sys

from astral import Observer
from astral.sun import elevation, sun
import imagehash
import numpy as np
import piexif
from PIL import Image, ImageDraw, ImageOps
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
DEMO_DATA_DIR = ROOT_DIR / "demo_data"

# Fixed IST timezone offset (UTC+5:30)
IST = timezone(timedelta(hours=5, minutes=30))

# Recycler Plant Location in Bangalore
PLANT_LAT = 13.0287
PLANT_LON = 77.5199


def to_exif_deg(val: float, loc: tuple[str, str]) -> tuple[tuple[tuple[int, int], tuple[int, int], tuple[int, int]], str]:
    abs_val = abs(val)
    d = int(abs_val)
    m = int((abs_val - d) * 60)
    s = int((abs_val - d - m / 60.0) * 360000)
    ref = loc[0] if val >= 0 else loc[1]
    return (((d, 1), (m, 1), (s, 100)), ref)


def create_exif_bytes(
    dt: datetime,
    lat: float | None = None,
    lon: float | None = None,
    software: str | None = None,
    modified: datetime | None = None,
) -> bytes:
    dt_str = dt.strftime("%Y:%m:%d %H:%M:%S").encode("utf-8")
    exif_ifd: dict = {
        piexif.ExifIFD.DateTimeOriginal: dt_str,
        piexif.ExifIFD.OffsetTimeOriginal: b"+05:30",
    }
    zeroth_ifd: dict = {
        piexif.ImageIFD.Make: b"Sony",
        piexif.ImageIFD.Model: b"Alpha 7",
    }
    if software:
        zeroth_ifd[piexif.ImageIFD.Software] = software.encode("utf-8")
    if modified:
        mod_str = modified.strftime("%Y:%m:%d %H:%M:%S").encode("utf-8")
        zeroth_ifd[piexif.ImageIFD.DateTime] = mod_str

    gps_ifd: dict = {}
    if lat is not None and lon is not None:
        lat_r, lat_ref = to_exif_deg(lat, ("N", "S"))
        lon_r, lon_ref = to_exif_deg(lon, ("E", "W"))
        gps_ifd = {
            piexif.GPSIFD.GPSLatitudeRef: lat_ref.encode("utf-8"),
            piexif.GPSIFD.GPSLatitude: lat_r,
            piexif.GPSIFD.GPSLongitudeRef: lon_ref.encode("utf-8"),
            piexif.GPSIFD.GPSLongitude: lon_r,
        }

    exif_dict = {"0th": zeroth_ifd, "Exif": exif_ifd, "GPS": gps_ifd}
    return piexif.dump(exif_dict)


def make_scene_image(pattern_type: str, seed: int = 42) -> Image.Image:
    np.random.seed(seed)
    arr = np.zeros((480, 640, 3), dtype=np.uint8)

    if pattern_type == "pool_orig":
        arr[:240, :] = [135, 206, 235]
        arr[240:, :] = [34, 139, 34]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.rectangle([150, 200, 350, 380], fill=(178, 34, 34))
        d.polygon([(150, 200), (250, 120), (350, 200)], fill=(80, 80, 80))
        d.ellipse([450, 50, 530, 130], fill=(255, 220, 0))
        return img

    elif pattern_type == "hero_sun":
        # Daylight yard with hard cast shadows
        arr[:200, :] = [100, 180, 240]
        arr[200:, :] = [180, 180, 175]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.rectangle([80, 160, 260, 360], fill=(70, 70, 90))
        d.polygon([(260, 360), (460, 440), (260, 440)], fill=(30, 30, 30))  # hard shadow
        d.rectangle([340, 220, 580, 380], fill=(200, 120, 30))
        d.polygon([(340, 380), (580, 380), (620, 450), (380, 450)], fill=(25, 25, 25))  # hard shadow
        return img

    elif pattern_type == "geo_distant":
        arr[:220, :] = [170, 210, 245]
        arr[220:, :] = [210, 180, 120]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.polygon([(0, 480), (300, 220), (340, 220), (640, 480)], fill=(60, 60, 60))
        d.ellipse([50, 40, 120, 110], fill=(255, 255, 180))
        return img

    elif pattern_type == "clean_b1":
        arr[:180, :] = [120, 190, 240]
        arr[180:, :] = [140, 140, 140]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.rectangle([100, 250, 540, 350], fill=(220, 220, 50))
        d.rectangle([200, 150, 440, 250], fill=(30, 90, 180))
        return img

    elif pattern_type == "clean_b2":
        arr[:180, :] = [140, 200, 250]
        arr[180:, :] = [100, 120, 100]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.ellipse([100, 100, 220, 400], fill=(200, 200, 210))
        d.ellipse([260, 100, 380, 400], fill=(200, 200, 210))
        d.ellipse([420, 100, 540, 400], fill=(200, 200, 210))
        return img

    elif pattern_type == "clean_b3":
        arr[:180, :] = [150, 210, 255]
        arr[180:, :] = [160, 160, 150]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.rectangle([50, 120, 120, 400], fill=(50, 50, 70))
        d.rectangle([520, 120, 590, 400], fill=(50, 50, 70))
        d.rectangle([120, 220, 520, 260], fill=(200, 40, 40))
        return img

    elif pattern_type == "twilight_c1":
        # Twilight sky
        arr[:240, :] = [80, 60, 120]
        arr[240:, :] = [30, 40, 40]
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        d.rectangle([200, 220, 440, 380], fill=(50, 50, 60))
        return img

    # Default fallback
    img = Image.fromarray(arr)
    return img


def make_slip_image(text_lines: list[str]) -> Image.Image:
    """Generate a clean synthetic weighbridge slip ticket image."""
    img = Image.new("RGB", (600, 800), color=(250, 250, 245))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 580, 780], outline=(180, 180, 180), width=2)
    d.rectangle([30, 30, 570, 100], fill=(230, 230, 230))
    d.text((50, 50), "SRI BALAJI WEIGHBRIDGE - AUTOMATED RECEIPT", fill=(20, 20, 20))
    
    y = 130
    for line in text_lines:
        d.text((50, y), line, fill=(30, 30, 30))
        y += 40
    return img


def get_phash_pair(img: Image.Image) -> tuple[str, str]:
    img_rgb = img.convert("RGB")
    h_norm = str(imagehash.phash(img_rgb))
    h_mirr = str(imagehash.phash(ImageOps.mirror(img_rgb)))
    return h_norm, h_mirr


def get_min_dist(h1: tuple[str, str], h2: tuple[str, str]) -> int:
    h1_direct = imagehash.hex_to_hash(h1[0])
    h2_direct = imagehash.hex_to_hash(h2[0])
    h2_mirror = imagehash.hex_to_hash(h2[1])
    return min(int(h1_direct - h2_direct), int(h1_direct - h2_mirror))


def build_demo_data() -> None:
    print("Generating SHADOWPROOF synthetic demo cases...")

    case_a_dir = DEMO_DATA_DIR / "caseA"
    case_b_dir = DEMO_DATA_DIR / "caseB"
    case_c_dir = DEMO_DATA_DIR / "caseC"
    cache_dir = DEMO_DATA_DIR / "cache"

    for d in (case_a_dir, case_b_dir, case_c_dir, cache_dir):
        d.mkdir(parents=True, exist_ok=True)

    obs = Observer(latitude=PLANT_LAT, longitude=PLANT_LON)

    # -------------------------------------------------------------
    # 1. Pool original image & seed pool.json
    # -------------------------------------------------------------
    pool_orig_img = make_scene_image("pool_orig", seed=101)
    pool_h = get_phash_pair(pool_orig_img)

    pool_entry = {
        "case_id": "seed_pool_prior_claim_992",
        "evidence_id": "P_HISTORICAL_01",
        "phash": pool_h[0],
        "phash_mirror": pool_h[1],
        "origin": "demo",
        "taken_local": "2026-08-15T11:45:00+05:30",
    }
    with open(DEMO_DATA_DIR / "pool.json", "w", encoding="utf-8") as f:
        json.dump([pool_entry], f, indent=2)

    # -------------------------------------------------------------
    # 2. Case A: The claim with 4 material contradictions
    # -------------------------------------------------------------
    # A1 (Hero): Bright daylight with hard shadows.
    # Stamped 35 min after sunset on 2026-09-12 (Sunset is 18:23:12 IST -> 18:58:00 IST).
    dt_a1 = datetime(2026, 9, 12, 18, 58, 0, tzinfo=IST)
    a1_img = make_scene_image("hero_sun", seed=102)
    a1_exif = create_exif_bytes(dt_a1, lat=PLANT_LAT, lon=PLANT_LON)
    a1_img.save(case_a_dir / "A1.jpg", format="JPEG", exif=a1_exif, quality=90)

    # A2: Mirrored copy of pool original, daytime stamp at plant.
    dt_a2 = datetime(2026, 9, 12, 12, 30, 0, tzinfo=IST)
    a2_img = ImageOps.mirror(pool_orig_img)
    a2_exif = create_exif_bytes(dt_a2, lat=PLANT_LAT, lon=PLANT_LON)
    a2_img.save(case_a_dir / "A2.jpg", format="JPEG", exif=a2_exif, quality=90)

    # A3: Daylight photo stamped 40 min after A2 at Chennai (13.0827, 80.2707, ~290 km away).
    dt_a3 = datetime(2026, 9, 12, 13, 10, 0, tzinfo=IST)
    a3_img = make_scene_image("geo_distant", seed=103)
    a3_exif = create_exif_bytes(dt_a3, lat=13.0827, lon=80.2707)
    a3_img.save(case_a_dir / "A3.jpg", format="JPEG", exif=a3_exif, quality=90)

    # S1: Reconciled slip: Gross 12000, Tare 4000, Net 8000
    s1_img = make_slip_image([
        "Slip No: SLIP-A-101",
        "Date: 2026-09-12    Time: 11:30",
        "Vehicle No: KA-01-EA-4912",
        "Gross: 12,000 kg",
        "Tare:   4,000 kg",
        "Net:    8,000 kg",
        "Material: E-Waste (Printed Circuit Boards)",
    ])
    s1_img.save(case_a_dir / "S1.jpg", format="JPEG", quality=90)
    with open(case_a_dir / "S1.json", "w", encoding="utf-8") as f:
        json.dump({
            "slip_no": "SLIP-A-101",
            "date": "2026-09-12",
            "time": "11:30",
            "vehicle_no": "KA-01-EA-4912",
            "gross_kg": 12000.0,
            "tare_kg": 4000.0,
            "net_kg": 8000.0,
            "material": "E-Waste (Printed Circuit Boards)",
            "legible": True,
            "confidence": 0.99,
        }, f, indent=2)

    # S2: Planted contradiction: Gross 11200, Tare 4980, stated Net 7100 (diff 880 kg)
    s2_img = make_slip_image([
        "Slip No: SLIP-A-102",
        "Date: 2026-09-12    Time: 14:30",
        "Vehicle No: KA-04-MB-8172",
        "Gross: 11,200 kg",
        "Tare:   4,980 kg",
        "Net:    7,100 kg",  # Arithmetic conflict: 11200 - 4980 = 6220 kg
        "Material: Shredded E-Waste Fractions",
    ])
    s2_img.save(case_a_dir / "S2.jpg", format="JPEG", quality=90)
    with open(case_a_dir / "S2.json", "w", encoding="utf-8") as f:
        json.dump({
            "slip_no": "SLIP-A-102",
            "date": "2026-09-12",
            "time": "14:30",
            "vehicle_no": "KA-04-MB-8172",
            "gross_kg": 11200.0,
            "tare_kg": 4980.0,
            "net_kg": 7100.0,
            "material": "Shredded E-Waste Fractions",
            "legible": True,
            "confidence": 0.98,
        }, f, indent=2)

    # Case A metadata (claimed_bundle_t = 8000 + 7100 = 15.1 t; capacity 90% -> 450 t of 500 t)
    case_a_meta = {
        "id": "caseA",
        "name": "Audit Sample 2026-09/A (Bengaluru Facility)",
        "recycler": "Apex Green Recyclers Ltd",
        "plant_lat": PLANT_LAT,
        "plant_lon": PLANT_LON,
        "capacity_t_per_month": 500.0,
        "claimed_monthly_t": 450.0,
        "claimed_bundle_t": 15.1,
        "period": "2026-09",
        "synthetic": True,
        "origin": "demo",
        "demo_key": "caseA",
        "created_at": "2026-10-07T09:00:00+05:30",
    }
    with open(case_a_dir / "case.json", "w", encoding="utf-8") as f:
        json.dump(case_a_meta, f, indent=2)

    # -------------------------------------------------------------
    # 3. Case B: Clean claim (zero fails, zero warns)
    # -------------------------------------------------------------
    dt_b1 = datetime(2026, 9, 10, 10, 30, 0, tzinfo=IST)
    b1_img = make_scene_image("clean_b1", seed=201)
    b1_exif = create_exif_bytes(dt_b1, lat=13.0288, lon=77.5200)
    b1_img.save(case_b_dir / "B1.jpg", format="JPEG", exif=b1_exif, quality=90)

    dt_b2 = datetime(2026, 9, 10, 12, 15, 0, tzinfo=IST)
    b2_img = make_scene_image("clean_b2", seed=202)
    b2_exif = create_exif_bytes(dt_b2, lat=13.0286, lon=77.5198)
    b2_img.save(case_b_dir / "B2.jpg", format="JPEG", exif=b2_exif, quality=90)

    dt_b3 = datetime(2026, 9, 10, 14, 0, 0, tzinfo=IST)
    b3_img = make_scene_image("clean_b3", seed=203)
    b3_exif = create_exif_bytes(dt_b3, lat=13.0289, lon=77.5201)
    b3_img.save(case_b_dir / "B3.jpg", format="JPEG", exif=b3_exif, quality=90)

    # Slips for Case B: Net sum 9.3 + 8.2 = 17.5 t
    s1_b_img = make_slip_image([
        "Slip No: SLIP-B-201",
        "Date: 2026-09-10    Time: 11:15",
        "Vehicle No: KA-03-AA-1122",
        "Gross: 14,500 kg",
        "Tare:   5,200 kg",
        "Net:    9,300 kg",
        "Material: Electronic Assembly Scrap",
    ])
    s1_b_img.save(case_b_dir / "S1.jpg", format="JPEG", quality=90)
    with open(case_b_dir / "S1.json", "w", encoding="utf-8") as f:
        json.dump({
            "slip_no": "SLIP-B-201",
            "date": "2026-09-10",
            "time": "11:15",
            "vehicle_no": "KA-03-AA-1122",
            "gross_kg": 14500.0,
            "tare_kg": 5200.0,
            "net_kg": 9300.0,
            "material": "Electronic Assembly Scrap",
            "legible": True,
            "confidence": 0.99,
        }, f, indent=2)

    s2_b_img = make_slip_image([
        "Slip No: SLIP-B-202",
        "Date: 2026-09-10    Time: 13:45",
        "Vehicle No: KA-03-BB-3344",
        "Gross: 12,800 kg",
        "Tare:   4,600 kg",
        "Net:    8,200 kg",
        "Material: Demanufactured Plastics & Metals",
    ])
    s2_b_img.save(case_b_dir / "S2.jpg", format="JPEG", quality=90)
    with open(case_b_dir / "S2.json", "w", encoding="utf-8") as f:
        json.dump({
            "slip_no": "SLIP-B-202",
            "date": "2026-09-10",
            "time": "13:45",
            "vehicle_no": "KA-03-BB-3344",
            "gross_kg": 12800.0,
            "tare_kg": 4600.0,
            "net_kg": 8200.0,
            "material": "Demanufactured Plastics & Metals",
            "legible": True,
            "confidence": 0.99,
        }, f, indent=2)

    case_b_meta = {
        "id": "caseB",
        "name": "Audit Sample 2026-09/B (Clean Routine Audit)",
        "recycler": "EcoVanguard Technologies Ltd",
        "plant_lat": PLANT_LAT,
        "plant_lon": PLANT_LON,
        "capacity_t_per_month": 400.0,
        "claimed_monthly_t": 300.0,  # 75% utilization (< 85% pass)
        "claimed_bundle_t": 17.5,    # exactly equals 9.3 + 8.2 t
        "period": "2026-09",
        "synthetic": True,
        "origin": "demo",
        "demo_key": "caseB",
        "created_at": "2026-10-07T09:00:00+05:30",
    }
    with open(case_b_dir / "case.json", "w", encoding="utf-8") as f:
        json.dump(case_b_meta, f, indent=2)

    # -------------------------------------------------------------
    # 4. Case C: Dev fixtures (warn-level test cases)
    # -------------------------------------------------------------
    # C1: Twilight capture (sun between -0.833 and -6.0 deg)
    dt_c1 = datetime(2026, 9, 12, 18, 30, 0, tzinfo=IST)
    c1_img = make_scene_image("twilight_c1", seed=301)
    c1_exif = create_exif_bytes(dt_c1, lat=PLANT_LAT, lon=PLANT_LON)
    c1_img.save(case_c_dir / "C1.jpg", format="JPEG", exif=c1_exif, quality=90)

    # C2: Missing GPS
    dt_c2 = datetime(2026, 9, 12, 11, 0, 0, tzinfo=IST)
    c2_img = make_scene_image("clean_b1", seed=302)
    c2_exif = create_exif_bytes(dt_c2, lat=None, lon=None)
    c2_img.save(case_c_dir / "C2.jpg", format="JPEG", exif=c2_exif, quality=90)

    # C3: Editor software tag in EXIF
    dt_c3 = datetime(2026, 9, 12, 12, 0, 0, tzinfo=IST)
    c3_img = make_scene_image("clean_b2", seed=303)
    c3_exif = create_exif_bytes(dt_c3, lat=PLANT_LAT, lon=PLANT_LON, software="Adobe Photoshop 2024")
    c3_img.save(case_c_dir / "C3.jpg", format="JPEG", exif=c3_exif, quality=90)

    # C4: Cropped near-duplicate of C1
    w_c, h_c = c1_img.size
    c4_img = c1_img.crop((int(w_c * 0.05), int(h_c * 0.05), int(w_c * 0.95), int(h_c * 0.95)))
    c4_exif = create_exif_bytes(dt_c1, lat=PLANT_LAT, lon=PLANT_LON)
    c4_img.save(case_c_dir / "C4.jpg", format="JPEG", exif=c4_exif, quality=90)

    # S1 for Case C: Dated in August (outside September period)
    s1_c_img = make_slip_image([
        "Slip No: SLIP-C-301",
        "Date: 2026-08-25    Time: 10:00",
        "Vehicle No: KA-05-CC-5566",
        "Gross: 10,000 kg",
        "Tare:   4,000 kg",
        "Net:    6,000 kg",
        "Material: Assorted E-Waste",
    ])
    s1_c_img.save(case_c_dir / "S1.jpg", format="JPEG", quality=90)
    with open(case_c_dir / "S1.json", "w", encoding="utf-8") as f:
        json.dump({
            "slip_no": "SLIP-C-301",
            "date": "2026-08-25",
            "time": "10:00",
            "vehicle_no": "KA-05-CC-5566",
            "gross_kg": 10000.0,
            "tare_kg": 4000.0,
            "net_kg": 6000.0,
            "material": "Assorted E-Waste",
            "legible": True,
            "confidence": 0.95,
        }, f, indent=2)

    case_c_meta = {
        "id": "caseC",
        "name": "Dev Fixtures (Boundary & Warning Conditions)",
        "recycler": "Test Fixture Recycling Systems",
        "plant_lat": PLANT_LAT,
        "plant_lon": PLANT_LON,
        "capacity_t_per_month": 400.0,
        "claimed_monthly_t": 250.0,
        "claimed_bundle_t": 6.0,
        "period": "2026-09",
        "synthetic": True,
        "origin": "demo",
        "demo_key": "caseC",
        "created_at": "2026-10-07T09:00:00+05:30",
    }
    with open(case_c_dir / "case.json", "w", encoding="utf-8") as f:
        json.dump(case_c_meta, f, indent=2)

    # -------------------------------------------------------------
    # 5. Manifest.yaml
    # -------------------------------------------------------------
    manifest = {
        "cases": [
            {
                "key": "caseA",
                "name": "Audit Sample 2026-09/A",
                "blurb": "Recycling claim with multi-faceted evidence records for September 2026.",
            },
            {
                "key": "caseB",
                "name": "Audit Sample 2026-09/B",
                "blurb": "Standard compliant recycling bundle submitted for audit review.",
            },
        ],
        "fixtures": [
            {
                "key": "caseC",
                "name": "Test Fixture Suite",
                "blurb": "Developer suite containing warning conditions and perimeter edge cases.",
            }
        ]
    }
    with open(DEMO_DATA_DIR / "manifest.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(manifest, f, sort_keys=False)

    # -------------------------------------------------------------
    # 6. Strict Invariant Assertions (Per Spec Patch v1.1 section 4)
    # -------------------------------------------------------------
    print("Verifying demo data invariants...")

    # Assertion 1: A1 stamped time gives sun elevation <= -6.5 deg
    elev_a1 = elevation(obs, dt_a1)
    print(f"  [Assert 1] A1 sun elevation: {elev_a1:.2f} deg (expected <= -6.5 deg)")
    assert elev_a1 <= -6.5, f"A1 elevation {elev_a1} exceeds -6.5 deg!"

    # Assertion 2: Every other Case A and Case B photo gives sun elevation >= 30 deg
    elev_a2 = elevation(obs, dt_a2)
    elev_a3 = elevation(Observer(latitude=13.0827, longitude=80.2707), dt_a3)
    elev_b1 = elevation(obs, dt_b1)
    elev_b2 = elevation(obs, dt_b2)
    elev_b3 = elevation(obs, dt_b3)

    daytime_elevs = [
        ("A2", elev_a2),
        ("A3", elev_a3),
        ("B1", elev_b1),
        ("B2", elev_b2),
        ("B3", elev_b3),
    ]
    for name, el in daytime_elevs:
        print(f"  [Assert 2] {name} sun elevation: {el:.2f} deg (expected >= 30.0 deg)")
        assert el >= 30.0, f"{name} sun elevation {el} is below 30 deg!"

    # Assertion 3: A2 mirror-aware pHash distance to pool original is <= 6
    h_a2_pair = get_phash_pair(a2_img)
    dist_a2_pool = get_min_dist(h_a2_pair, pool_h)
    print(f"  [Assert 3] A2 vs Pool pHash distance: {dist_a2_pool} bits (expected <= 6)")
    assert dist_a2_pool <= 6, f"A2 vs Pool pHash distance {dist_a2_pool} exceeds 6 bits!"

    # Assertion 4: Minimum pairwise pHash distance inside Case B, and between Case B and pool, is > 20
    h_b1_pair = get_phash_pair(b1_img)
    h_b2_pair = get_phash_pair(b2_img)
    h_b3_pair = get_phash_pair(b3_img)

    dist_b1_b2 = get_min_dist(h_b1_pair, h_b2_pair)
    dist_b1_b3 = get_min_dist(h_b1_pair, h_b3_pair)
    dist_b2_b3 = get_min_dist(h_b2_pair, h_b3_pair)
    dist_b1_pool = get_min_dist(h_b1_pair, pool_h)
    dist_b2_pool = get_min_dist(h_b2_pair, pool_h)
    dist_b3_pool = get_min_dist(h_b3_pair, pool_h)

    b_dists = [
        ("B1 vs B2", dist_b1_b2),
        ("B1 vs B3", dist_b1_b3),
        ("B2 vs B3", dist_b2_b3),
        ("B1 vs Pool", dist_b1_pool),
        ("B2 vs Pool", dist_b2_pool),
        ("B3 vs Pool", dist_b3_pool),
    ]
    for pair_name, d_val in b_dists:
        print(f"  [Assert 4] {pair_name}: {d_val} bits (expected > 20)")
        assert d_val > 20, f"{pair_name} distance {d_val} is not > 20 bits!"

    # Assertion 5: Case B slips satisfy |gross - tare - net| <= 5 kg and net sum within 5% of claim
    s1_diff = abs(14500.0 - 5200.0 - 9300.0)
    s2_diff = abs(12800.0 - 4600.0 - 8200.0)
    net_sum_t = (9300.0 + 8200.0) / 1000.0
    rel_tonnage = abs(net_sum_t - 17.5) / 17.5

    print(f"  [Assert 5] Case B slip 1 diff: {s1_diff} kg, slip 2 diff: {s2_diff} kg (expected <= 5 kg)")
    assert s1_diff <= 5.0 and s2_diff <= 5.0, "Case B slip arithmetic discrepancy exceeds 5 kg!"
    print(f"  [Assert 5] Case B net sum: {net_sum_t} t vs claimed 17.5 t (rel: {rel_tonnage:.3f} <= 0.05)")
    assert rel_tonnage <= 0.05, f"Case B net sum relative diff {rel_tonnage} exceeds 5%!"

    print("\nAll demo data invariants verified and passed successfully!")


def main() -> None:
    try:
        build_demo_data()
        sys.exit(0)
    except AssertionError as e:
        print(f"\nINVARIANT ASSERTION FAILURE: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
