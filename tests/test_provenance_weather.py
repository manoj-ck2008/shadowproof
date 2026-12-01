"""Tests for offline C2PA provenance validation and cached weather_scene check."""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import pathlib
from PIL import Image
import pytest

from shadowproof.checks.common import IST
from shadowproof.checks.provenance import check_provenance
from shadowproof.checks.weather_scene import check_weather_scene
from shadowproof.core.models import Evidence, ExifInfo
from shadowproof.observers.schemas import SceneAnalysis


def _sign_test_jpeg(tmp_path: pathlib.Path, ai_disclosed: bool = False) -> pathlib.Path:
    c2pa = pytest.importorskip("c2pa")
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    now = datetime.now(timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SHADOWPROOF Test Root CA")])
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
    leaf_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SHADOWPROOF Leaf Signer")])
    leaf_cert = (
        x509.CertificateBuilder()
        .subject_name(leaf_name).issuer_name(ca_name).public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=30))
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

    src_p = tmp_path / f"src_{ai_disclosed}.jpg"
    dst_p = tmp_path / f"signed_{ai_disclosed}.jpg"
    Image.new("RGB", (160, 120), (40, 110, 190)).save(src_p, format="JPEG")

    dst_type = (
        "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"
        if ai_disclosed
        else "http://cv.iptc.org/newscodes/digitalsourcetype/digitalCapture"
    )
    signer = c2pa.Signer.from_info(
        c2pa.C2paSignerInfo(alg=c2pa.C2paSigningAlg.ES256, sign_cert=chain_pem, private_key=key_pem, ta_url=None)
    )
    manifest_def = {
        "claim_generator_info": [{"name": "shadowproof-test", "version": "2.0"}],
        "assertions": [
            {"label": "c2pa.actions", "data": {"actions": [{"action": "c2pa.created", "digitalSourceType": dst_type}]}}
        ],
    }
    c2pa.Builder(manifest_def).sign_file(str(src_p), str(dst_p), signer)
    return dst_p


def test_c2pa_unsigned_self_signed_mismatch_and_ai_disclosed(tmp_path):
    ev = Evidence(id="P1", case_id="c1", kind="photo", filename="P1.jpg", sha256="sha1")

    # 1. Plain unsigned JPEG -> info
    plain = tmp_path / "plain.jpg"
    Image.new("RGB", (64, 64), (100, 100, 100)).save(plain, format="JPEG")
    res_plain = check_provenance(ev, plain)[0]
    assert res_plain.status == "info"
    assert res_plain.data["rule"] == "c2pa_unsigned"

    # 2. Valid self-signed C2PA JPEG -> info (c2pa_valid_untrusted_ca)
    signed = _sign_test_jpeg(tmp_path, ai_disclosed=False)
    res_signed = check_provenance(ev, signed)[0]
    assert res_signed.status == "info"
    assert res_signed.data["rule"] == "c2pa_valid_untrusted_ca"

    # 3. Byte-modified C2PA JPEG -> fail (c2pa_integrity_mismatch)
    modified = tmp_path / "modified.jpg"
    raw = bytearray(signed.read_bytes())
    raw[-25] ^= 0xFF
    modified.write_bytes(bytes(raw))
    res_mod = check_provenance(ev, modified)[0]
    assert res_mod.status == "fail"
    assert res_mod.data["rule"] == "c2pa_integrity_mismatch"

    # 4. AI-disclosed C2PA JPEG -> fail (c2pa_ai_disclosed)
    ai_signed = _sign_test_jpeg(tmp_path, ai_disclosed=True)
    res_ai = check_provenance(ev, ai_signed)[0]
    assert res_ai.status == "fail"
    assert res_ai.data["rule"] == "c2pa_ai_disclosed"


def test_weather_scene_cached_warning_and_offline_info(tmp_path):
    ev = Evidence(
        id="W1",
        case_id="c1",
        kind="photo",
        filename="W1.jpg",
        sha256="w1",
        exif=ExifInfo(taken_local=datetime(2026, 9, 12, 13, 0, tzinfo=IST), lat=13.03, lon=77.52),
    )
    obs = SceneAnalysis(time_of_day="daylight", sky_visible=True, hard_shadows_visible=True, confidence=0.95)

    # Offline uncached -> info
    res_off = asyncio.run(check_weather_scene(ev, obs, 13.03, 77.52, offline_mode=True, cache_dir=tmp_path))[0]
    assert res_off.status == "info"

    # Populate cached heavy storm weather -> warn (never fail)
    cache_file = tmp_path / "13.03_77.52_2026-09-12.json"
    hourly_len = 24
    cache_file.write_text(
        json.dumps(
            {
                "hourly": {
                    "cloud_cover": [100] * hourly_len,
                    "precipitation": [8.5] * hourly_len,
                    "direct_normal_irradiance": [10.0] * hourly_len,
                }
            }
        ),
        encoding="utf-8",
    )
    res_warn = asyncio.run(check_weather_scene(ev, obs, 13.03, 77.52, offline_mode=True, cache_dir=tmp_path))[0]
    assert res_warn.status == "warn"
