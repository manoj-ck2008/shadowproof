"""Tests for RFC 8785 JCS hashing, Ed25519 signing, pyHanko fallback, and .spbundle.zip."""

import io
import json
import zipfile
import pytest

from shadowproof.crypto import (
    Ed25519Signer,
    compute_canonical_bytes,
    compute_canonical_hash,
    export_spbundle,
    sign_pdf_pades,
    verify_spbundle,
)


def test_rfc8785_jcs_vectors_and_finite_guard():
    d1 = {"canon_version": "jcs-rfc8785-v1", "b": 1.0, "a": {"unicode": "भारत ⚡"}}
    d2 = {"a": {"unicode": "भारत ⚡"}, "b": 1, "canon_version": "jcs-rfc8785-v1"}
    assert compute_canonical_bytes(d1) == compute_canonical_bytes(d2)
    assert compute_canonical_hash(d1) == compute_canonical_hash(d2)

    with pytest.raises(ValueError):
        compute_canonical_bytes({"canon_version": "jcs-rfc8785-v1", "bad": float("nan")})


def test_legacy_v1_fallback_without_canon_version():
    legacy = {"b": 2, "a": 1}
    assert compute_canonical_bytes(legacy) == b'{"a":1,"b":2}'


def test_ed25519_signing_and_spbundle_roundtrip_and_tamper(tmp_path):
    priv_p, pub_p, fp = Ed25519Signer.generate_keypair_files(tmp_path)
    signer = Ed25519Signer.from_pem_file(priv_p)
    wrong_signer = Ed25519Signer.generate()

    report = {
        "canon_version": "jcs-rfc8785-v1",
        "case": {"id": "case_crypto_1"},
        "evidence": [{"id": "P1", "kind": "photo", "filename": "P1.jpg", "sha256": "deadbeef"}],
        "material_inconsistencies": 1,
        "report_hash": "",
    }
    rep_hash = compute_canonical_hash(report)
    report["report_hash"] = rep_hash
    sig = signer.sign_hash(rep_hash)
    report["signature"] = sig.model_dump(mode="json")

    assert Ed25519Signer.verify_hash_signature(rep_hash, sig.value_b64, pub_p.read_bytes()) is True
    assert Ed25519Signer.verify_hash_signature(rep_hash, sig.value_b64, wrong_signer.public_pem()) is False

    # 1-byte tamper in signature fails
    bad_sig = ("A" if sig.value_b64[0] != "A" else "B") + sig.value_b64[1:]
    assert Ed25519Signer.verify_hash_signature(rep_hash, bad_sig, pub_p.read_bytes()) is False

    # PAdES graceful fallback when no cert configured
    pdf_bytes, signed_ok, notice = sign_pdf_pades(b"%PDF-1.4\n%%EOF\n")
    assert signed_ok is False
    assert "unsigned" in notice.lower()

    bundle_bytes = export_spbundle(report, pdf_bytes, pubkey_pem=pub_p.read_bytes())
    bundle_file = tmp_path / "test.spbundle.zip"
    bundle_file.write_bytes(bundle_bytes)

    res_ok = verify_spbundle(bundle_file, trusted_pubkey_pem=pub_p)
    assert res_ok.ok is True
    assert res_ok.hash_match is True
    assert res_ok.manifest_match is True
    assert res_ok.signature_valid is True
    assert res_ok.trusted_key_pinned is True

    # Tamper 1 bit inside report.json in bundle
    tampered_file = tmp_path / "tampered.spbundle.zip"
    with zipfile.ZipFile(bundle_file, "r") as zin, zipfile.ZipFile(tampered_file, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "report.json":
                parsed = json.loads(data.decode("utf-8"))
                parsed["material_inconsistencies"] = 0
                data = json.dumps(parsed).encode("utf-8")
            zout.writestr(item, data)

    res_bad = verify_spbundle(tampered_file, trusted_pubkey_pem=pub_p)
    assert res_bad.ok is False
    assert res_bad.hash_match is False
    assert res_bad.manifest_match is False
