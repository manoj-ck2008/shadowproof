#!/usr/bin/env python3
"""Generate documentary demo cases, authentic thermal slips, pool seed, and assert invariants.

Exits non-zero on any invariant assertion failure.
"""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

from astral import Observer
from astral.sun import elevation
import imagehash
import numpy as np
import piexif
from PIL import Image, ImageDraw, ImageFont, ImageOps
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
DEMO_DATA_DIR = ROOT_DIR / "demo_data"
SOURCES_DIR = DEMO_DATA_DIR / "sources"

IST = timezone(timedelta(hours=5, minutes=30))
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
        zeroth_ifd[piexif.ImageIFD.DateTime] = modified.strftime("%Y:%m:%d %H:%M:%S").encode("utf-8")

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

    return piexif.dump({"0th": zeroth_ifd, "Exif": exif_ifd, "GPS": gps_ifd})


def load_source_photo(filename: str) -> Image.Image:
    src = SOURCES_DIR / filename
    if src.exists():
        with Image.open(src) as im:
            return ImageOps.exif_transpose(im).convert("RGB").resize((1280, 853), Image.Resampling.LANCZOS)
    return Image.new("RGB", (1280, 853), (120, 160, 210))


def _load_mono_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/lucon.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for c in candidates:
        p = Path(c)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_slip_image(text_lines: list[str], serial_code: str = "SP-WB-001", seed: int = 17) -> Image.Image:
    """Render an authentic thermal weighbridge ticket with paper grain, barcode, stamp, and 1.2 deg scan tilt."""
    rng = np.random.default_rng(seed)
    w, h = 680, 920
    # Subtle off-white thermal paper grain
    base = np.full((h, w, 3), [245, 243, 236], dtype=np.int16)
    noise = rng.integers(-6, 7, size=(h, w, 1))
    paper = np.clip(base + noise, 225, 252).astype(np.uint8)
    img = Image.fromarray(paper, mode="RGB")
    d = ImageDraw.Draw(img)

    font_hdr = _load_mono_font(22)
    font_sub = _load_mono_font(15)
    font_body = _load_mono_font(18)
    font_small = _load_mono_font(13)

    # Ticket outer border
    d.rectangle([28, 28, w - 28, h - 28], outline=(160, 158, 150), width=2)
    d.rectangle([36, 36, w - 36, 128], fill=(232, 230, 222), outline=(185, 182, 174), width=1)
    d.text((54, 52), "SRI BALAJI DIGITAL WEIGHBRIDGE", fill=(20, 24, 32), font=font_hdr)
    d.text((54, 86), "NH-48 PEENYA INDUSTRIAL AREA, BENGALURU", fill=(68, 74, 86), font=font_sub)

    # Dashed divider
    for x in range(44, w - 44, 14):
        d.line([(x, 146), (min(x + 8, w - 44), 146)], fill=(120, 120, 120), width=2)

    y = 172
    for line in text_lines:
        is_weight = any(k in line for k in ("Gross:", "Tare:", "Net:"))
        color = (15, 20, 28) if is_weight else (38, 44, 54)
        d.text((54, y), line, fill=color, font=font_body)
        y += 48
        if "Vehicle No:" in line:
            for x in range(44, w - 44, 14):
                d.line([(x, y - 16), (min(x + 8, w - 44), y - 16)], fill=(140, 140, 140), width=1)

    for x in range(44, w - 44, 14):
        d.line([(x, y + 8), (min(x + 8, w - 44), y + 8)], fill=(120, 120, 120), width=2)

    # Circular facility ink stamp
    cx, cy, r = w - 138, y + 115, 62
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(37, 78, 145), width=3)
    d.ellipse([cx - r + 7, cy - r + 7, cx + r - 7, cy + r - 7], outline=(37, 78, 145), width=1)
    d.text((cx - 42, cy - 16), "WEIGHED", fill=(37, 78, 145), font=font_sub)
    d.text((cx - 46, cy + 4), "CALIBRATED", fill=(37, 78, 145), font=font_small)

    # Code128-style barcode bars
    bx = 58
    by = h - 170
    bar_rng = np.random.default_rng(abs(hash(serial_code)) % (2**31))
    while bx < w - 240:
        bw = int(bar_rng.choice([2, 3, 5, 6]))
        gap = int(bar_rng.choice([2, 3, 4]))
        d.rectangle([bx, by, bx + bw, by + 62], fill=(22, 24, 28))
        bx += bw + gap
    d.text((58, by + 70), f"* {serial_code} *", fill=(45, 48, 56), font=font_sub)

    # Explicit synthetic audit fixture footer
    d.text((54, h - 62), "SYNTHETIC AUDIT FIXTURE - SHADOWPROOF DEMO", fill=(110, 112, 118), font=font_small)

    # Subtle 1.2 deg scan tilt
    tilted = img.rotate(1.2, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=(236, 234, 228))
    return tilted


def get_phash_pair(img: Image.Image) -> tuple[str, str]:
    img_rgb = img.convert("RGB")
    return str(imagehash.phash(img_rgb)), str(imagehash.phash(ImageOps.mirror(img_rgb)))


def get_min_dist(h1: tuple[str, str], h2: tuple[str, str]) -> int:
    h1_direct = imagehash.hex_to_hash(h1[0])
    h2_direct = imagehash.hex_to_hash(h2[0])
    h2_mirror = imagehash.hex_to_hash(h2[1])
    return min(int(h1_direct - h2_direct), int(h1_direct - h2_mirror))


def _create_signed_c2pa_copy(src_img: Image.Image, dest_path: Path, exif_bytes: bytes) -> bool:
    """Optionally embed a valid self-signed C2PA Content Credentials manifest for Case D."""
    tmp_src = dest_path.with_suffix(".tmp.jpg")
    src_img.save(tmp_src, format="JPEG", exif=exif_bytes, quality=76)
    try:
        import c2pa
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        now = datetime.now(timezone.utc)
        ca_key = ec.generate_private_key(ec.SECP256R1())
        ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SHADOWPROOF Demo Root CA")])
        ca_cert = (
            x509.CertificateBuilder()
            .subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
            .add_extension(x509.BasicConstraints(ca=True, path_length=1), critical=True)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True, content_commitment=False, key_encipherment=False,
                    data_encipherment=False, key_agreement=False, key_cert_sign=True,
                    crl_sign=True, encipher_only=False, decipher_only=False,
                ),
                critical=True,
            )
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256())
        )
        leaf_key = ec.generate_private_key(ec.SECP256R1())
        leaf_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SHADOWPROOF Field Camera Demo")])
        leaf_cert = (
            x509.CertificateBuilder()
            .subject_name(leaf_name).issuer_name(ca_name).public_key(leaf_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True, content_commitment=False, key_encipherment=False,
                    data_encipherment=False, key_agreement=False, key_cert_sign=False,
                    crl_sign=False, encipher_only=False, decipher_only=False,
                ),
                critical=True,
            )
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.EMAIL_PROTECTION]), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(leaf_key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256())
        )
        chain_pem = leaf_cert.public_bytes(serialization.Encoding.PEM) + ca_cert.public_bytes(serialization.Encoding.PEM)
        key_pem = leaf_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        signer = c2pa.Signer.from_info(
            c2pa.C2paSignerInfo(alg=c2pa.C2paSigningAlg.ES256, sign_cert=chain_pem, private_key=key_pem, ta_url=None)
        )
        manifest_def = {
            "claim_generator_info": [{"name": "shadowproof-demo-capture", "version": "2.0"}],
            "assertions": [
                {
                    "label": "c2pa.actions",
                    "data": {
                        "actions": [
                            {
                                "action": "c2pa.created",
                                "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/digitalCapture",
                            }
                        ]
                    },
                }
            ],
        }
        c2pa.Builder(manifest_def).sign_file(str(tmp_src), str(dest_path), signer)
        tmp_src.unlink(missing_ok=True)
        return True
    except Exception:
        tmp_src.replace(dest_path)
        return False


def build_demo_data() -> None:
    print("Generating SHADOWPROOF v2.0 documentary demo cases...")

    case_a_dir = DEMO_DATA_DIR / "caseA"
    case_b_dir = DEMO_DATA_DIR / "caseB"
    case_c_dir = DEMO_DATA_DIR / "caseC"
    case_d_dir = DEMO_DATA_DIR / "caseD"
    cache_dir = DEMO_DATA_DIR / "cache"

    for d in (case_a_dir, case_b_dir, case_c_dir, case_d_dir, cache_dir):
        d.mkdir(parents=True, exist_ok=True)

    obs = Observer(latitude=PLANT_LAT, longitude=PLANT_LON)

    # 1. Pool original image & seed pool.json
    pool_orig_img = load_source_photo("pool_orig.jpg")
    pool_orig_img.save(DEMO_DATA_DIR / "pool_orig.jpg", format="JPEG", quality=74, optimize=True)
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

    # 2. Case A: 4 material contradictions
    dt_a1 = datetime(2026, 9, 12, 18, 58, 0, tzinfo=IST)
    a1_img = load_source_photo("A1_hero_sun.jpg")
    a1_img.save(case_a_dir / "A1.jpg", format="JPEG", exif=create_exif_bytes(dt_a1, lat=PLANT_LAT, lon=PLANT_LON), quality=74, optimize=True)

    dt_a2 = datetime(2026, 9, 12, 12, 30, 0, tzinfo=IST)
    a2_img = ImageOps.mirror(pool_orig_img)
    a2_img.save(case_a_dir / "A2.jpg", format="JPEG", exif=create_exif_bytes(dt_a2, lat=PLANT_LAT, lon=PLANT_LON), quality=74, optimize=True)

    dt_a3 = datetime(2026, 9, 12, 13, 10, 0, tzinfo=IST)
    a3_img = load_source_photo("A3_distant_yard.jpg")
    a3_img.save(case_a_dir / "A3.jpg", format="JPEG", exif=create_exif_bytes(dt_a3, lat=13.0827, lon=80.2707), quality=74, optimize=True)

    s1_img = make_slip_image([
        "Slip No: SLIP-A-101",
        "Date: 2026-09-12    Time: 11:30",
        "Vehicle No: KA-01-EA-4912",
        "Gross: 12,000 kg",
        "Tare:   4,000 kg",
        "Net:    8,000 kg",
        "Material: E-Waste (Printed Circuit Boards)",
    ], serial_code="SLIP-A-101", seed=101)
    s1_img.save(case_a_dir / "S1.jpg", format="JPEG", quality=82, optimize=True)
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

    s2_img = make_slip_image([
        "Slip No: SLIP-A-102",
        "Date: 2026-09-12    Time: 14:30",
        "Vehicle No: KA-04-MB-8172",
        "Gross: 11,200 kg",
        "Tare:   4,980 kg",
        "Net:    7,100 kg",
        "Material: Shredded E-Waste Fractions",
    ], serial_code="SLIP-A-102", seed=102)
    s2_img.save(case_a_dir / "S2.jpg", format="JPEG", quality=82, optimize=True)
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

    # 3. Case B: Clean claim (zero fails, zero warns)
    dt_b1 = datetime(2026, 9, 10, 10, 30, 0, tzinfo=IST)
    b1_img = load_source_photo("B1_weighbridge.jpg")
    b1_img.save(case_b_dir / "B1.jpg", format="JPEG", exif=create_exif_bytes(dt_b1, lat=13.0288, lon=77.5200), quality=74, optimize=True)

    dt_b2 = datetime(2026, 9, 10, 12, 15, 0, tzinfo=IST)
    b2_img = load_source_photo("B2_sorting_bay.jpg")
    b2_img.save(case_b_dir / "B2.jpg", format="JPEG", exif=create_exif_bytes(dt_b2, lat=13.0286, lon=77.5198), quality=74, optimize=True)

    dt_b3 = datetime(2026, 9, 10, 14, 0, 0, tzinfo=IST)
    b3_img = load_source_photo("B3_facility_gate.jpg")
    b3_img.save(case_b_dir / "B3.jpg", format="JPEG", exif=create_exif_bytes(dt_b3, lat=13.0289, lon=77.5201), quality=74, optimize=True)

    s1_b_img = make_slip_image([
        "Slip No: SLIP-B-201",
        "Date: 2026-09-10    Time: 11:15",
        "Vehicle No: KA-03-AA-1122",
        "Gross: 14,500 kg",
        "Tare:   5,200 kg",
        "Net:    9,300 kg",
        "Material: Electronic Assembly Scrap",
    ], serial_code="SLIP-B-201", seed=201)
    s1_b_img.save(case_b_dir / "S1.jpg", format="JPEG", quality=82, optimize=True)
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
    ], serial_code="SLIP-B-202", seed=202)
    s2_b_img.save(case_b_dir / "S2.jpg", format="JPEG", quality=82, optimize=True)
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
        "claimed_monthly_t": 300.0,
        "claimed_bundle_t": 17.5,
        "period": "2026-09",
        "synthetic": True,
        "origin": "demo",
        "demo_key": "caseB",
        "created_at": "2026-10-07T09:00:00+05:30",
    }
    with open(case_b_dir / "case.json", "w", encoding="utf-8") as f:
        json.dump(case_b_meta, f, indent=2)

    # 4. Case C: Dev fixtures (warning & boundary conditions)
    dt_c1 = datetime(2026, 9, 12, 18, 30, 0, tzinfo=IST)
    c1_img = load_source_photo("C1_dusk_yard.jpg")
    c1_img.save(case_c_dir / "C1.jpg", format="JPEG", exif=create_exif_bytes(dt_c1, lat=PLANT_LAT, lon=PLANT_LON), quality=74, optimize=True)

    dt_c2 = datetime(2026, 9, 12, 11, 0, 0, tzinfo=IST)
    c2_img = load_source_photo("B1_weighbridge.jpg")
    c2_img.save(case_c_dir / "C2.jpg", format="JPEG", exif=create_exif_bytes(dt_c2, lat=None, lon=None), quality=74, optimize=True)

    dt_c3 = datetime(2026, 9, 12, 12, 0, 0, tzinfo=IST)
    c3_img = load_source_photo("B2_sorting_bay.jpg")
    c3_img.save(case_c_dir / "C3.jpg", format="JPEG", exif=create_exif_bytes(dt_c3, lat=PLANT_LAT, lon=PLANT_LON, software="Adobe Photoshop 2024"), quality=74, optimize=True)

    w_c, h_c = c1_img.size
    c4_img = c1_img.crop((int(w_c * 0.05), int(h_c * 0.05), int(w_c * 0.95), int(h_c * 0.95)))
    c4_img.save(case_c_dir / "C4.jpg", format="JPEG", exif=create_exif_bytes(dt_c1, lat=PLANT_LAT, lon=PLANT_LON), quality=74, optimize=True)

    s1_c_img = make_slip_image([
        "Slip No: SLIP-C-301",
        "Date: 2026-08-25    Time: 10:00",
        "Vehicle No: KA-05-CC-5566",
        "Gross: 10,000 kg",
        "Tare:   4,000 kg",
        "Net:    6,000 kg",
        "Material: Assorted E-Waste",
    ], serial_code="SLIP-C-301", seed=301)
    s1_c_img.save(case_c_dir / "S1.jpg", format="JPEG", quality=82, optimize=True)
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

    # 5. Case D: C2PA Content Credentials + CPCB Energy-Balance Showcase Fixture
    dt_d1 = datetime(2026, 9, 14, 11, 20, 0, tzinfo=IST)
    _create_signed_c2pa_copy(b1_img, case_d_dir / "D1.jpg", create_exif_bytes(dt_d1, lat=PLANT_LAT, lon=PLANT_LON))
    case_d_meta = {
        "id": "caseD",
        "name": "Dev Fixture D (C2PA Provenance & Low-kWh Energy Balance)",
        "recycler": "ShredTech Compliance Showcase Ltd",
        "plant_lat": PLANT_LAT,
        "plant_lon": PLANT_LON,
        "capacity_t_per_month": 500.0,
        "claimed_monthly_t": 400.0,
        "claimed_bundle_t": 0.0,
        "monthly_electricity_kwh": 1200.0,
        "process_type": "mechanical_shredding",
        "period": "2026-09",
        "synthetic": True,
        "origin": "demo",
        "demo_key": "caseD",
        "created_at": "2026-10-07T09:00:00+05:30",
    }
    with open(case_d_dir / "case.json", "w", encoding="utf-8") as f:
        json.dump(case_d_meta, f, indent=2)

    # 6. Manifest.yaml (keep Case A and Case B as UI-visible demo cases)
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
            },
            {
                "key": "caseD",
                "name": "C2PA & Energy Balance Showcase",
                "blurb": "Fixture with embedded C2PA Content Credentials and low-kWh mechanical shredding intensity.",
            },
        ],
    }
    with open(DEMO_DATA_DIR / "manifest.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(manifest, f, sort_keys=False)

    # 7. Strict Invariant Assertions
    print("Verifying demo data invariants...")
    elev_a1 = elevation(obs, dt_a1)
    assert elev_a1 <= -6.5, f"A1 elevation {elev_a1} exceeds -6.5 deg!"

    for name, el in [
        ("A2", elevation(obs, dt_a2)),
        ("A3", elevation(Observer(latitude=13.0827, longitude=80.2707), dt_a3)),
        ("B1", elevation(obs, dt_b1)),
        ("B2", elevation(obs, dt_b2)),
        ("B3", elevation(obs, dt_b3)),
    ]:
        assert el >= 30.0, f"{name} sun elevation {el} is below 30 deg!"

    h_a2_pair = get_phash_pair(a2_img)
    dist_a2_pool = get_min_dist(h_a2_pair, pool_h)
    assert dist_a2_pool <= 6, f"A2 vs Pool pHash distance {dist_a2_pool} exceeds 6 bits!"

    h_b1_pair, h_b2_pair, h_b3_pair = get_phash_pair(b1_img), get_phash_pair(b2_img), get_phash_pair(b3_img)
    for pair_name, d_val in [
        ("B1 vs B2", get_min_dist(h_b1_pair, h_b2_pair)),
        ("B1 vs B3", get_min_dist(h_b1_pair, h_b3_pair)),
        ("B2 vs B3", get_min_dist(h_b2_pair, h_b3_pair)),
        ("B1 vs Pool", get_min_dist(h_b1_pair, pool_h)),
        ("B2 vs Pool", get_min_dist(h_b2_pair, pool_h)),
        ("B3 vs Pool", get_min_dist(h_b3_pair, pool_h)),
    ]:
        assert d_val > 20, f"{pair_name} distance {d_val} is not > 20 bits!"

    assert abs(14500.0 - 5200.0 - 9300.0) <= 5.0
    assert abs(12800.0 - 4600.0 - 8200.0) <= 5.0
    assert abs((9300.0 + 8200.0) / 1000.0 - 17.5) / 17.5 <= 0.05
    print("All demo data invariants verified and passed successfully!")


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
