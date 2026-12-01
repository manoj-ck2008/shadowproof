"""Portable self-verifying .spbundle.zip exporter and offline verifier."""

from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from typing import Any
import zipfile

from pydantic import BaseModel

from shadowproof.crypto.canonical import compute_canonical_hash
from shadowproof.crypto.signing import Ed25519Signer


class BundleVerificationResult(BaseModel):
    ok: bool
    hash_match: bool
    manifest_match: bool
    signature_valid: bool | None = None
    trusted_key_pinned: bool = False
    report_hash: str
    case_id: str | None = None
    key_fingerprint: str | None = None
    errors: list[str] = []


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def export_spbundle(
    report_dict: dict[str, Any],
    pdf_bytes: bytes,
    pubkey_pem: bytes | None = None,
    evidence_paths: dict[str, Path] | None = None,
    include_evidence: bool = False,
) -> bytes:
    """Create a self-verifying .spbundle.zip archive in memory."""
    report_json_bytes = json.dumps(report_dict, indent=2, ensure_ascii=False).encode("utf-8")

    ev_digests = []
    for ev in report_dict.get("evidence", []):
        ev_digests.append(
            {
                "id": ev.get("id"),
                "kind": ev.get("kind"),
                "filename": ev.get("filename"),
                "sha256": ev.get("sha256"),
                "phash": ev.get("phash"),
                "phash_mirror": ev.get("phash_mirror"),
                "dihedral_hashes": ev.get("dihedral_hashes"),
            }
        )
    ev_digests_bytes = json.dumps(ev_digests, indent=2, ensure_ascii=False).encode("utf-8")

    files_map: dict[str, bytes] = {
        "report.json": report_json_bytes,
        "report.pdf": pdf_bytes,
        "evidence_digests.json": ev_digests_bytes,
    }

    sig = report_dict.get("signature")
    if isinstance(sig, dict) and sig.get("value_b64"):
        files_map["report.sig"] = str(sig["value_b64"]).encode("ascii")

    if pubkey_pem:
        files_map["public_key.pem"] = pubkey_pem

    if include_evidence and evidence_paths:
        for ev_filename, f_path in evidence_paths.items():
            if f_path.exists():
                safe_name = Path(ev_filename).name
                files_map[f"evidence/{safe_name}"] = f_path.read_bytes()

    manifest = {
        "schema_version": "spbundle-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "case_id": report_dict.get("case", {}).get("id"),
        "report_hash": report_dict.get("report_hash"),
        "canon_version": report_dict.get("canon_version"),
        "files": {name: _sha256_bytes(blob) for name, blob in sorted(files_map.items())},
    }
    manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")

    out_buf = io.BytesIO()
    with zipfile.ZipFile(out_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", manifest_bytes)
        for name, blob in sorted(files_map.items()):
            zf.writestr(name, blob)
    return out_buf.getvalue()


def verify_spbundle(
    bundle_path: Path,
    trusted_pubkey_pem: Path | bytes | None = None,
) -> BundleVerificationResult:
    """Verify every file digest, RFC 8785 report hash, and Ed25519 signature offline."""
    errors: list[str] = []
    if not bundle_path.exists():
        return BundleVerificationResult(
            ok=False,
            hash_match=False,
            manifest_match=False,
            report_hash="",
            errors=[f"Bundle not found: {bundle_path}"],
        )

    with zipfile.ZipFile(bundle_path, "r") as zf:
        names = set(zf.namelist())
        if "manifest.json" not in names or "report.json" not in names:
            return BundleVerificationResult(
                ok=False,
                hash_match=False,
                manifest_match=False,
                report_hash="",
                errors=["Missing manifest.json or report.json in bundle"],
            )

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        manifest_match = True
        for fname, expected_sha in manifest.get("files", {}).items():
            if ".." in fname or fname.startswith("/"):
                manifest_match = False
                errors.append(f"Unsafe archive entry path: {fname}")
                continue
            if fname not in names:
                manifest_match = False
                errors.append(f"Missing archived file: {fname}")
                continue
            actual_sha = _sha256_bytes(zf.read(fname))
            if actual_sha != expected_sha:
                manifest_match = False
                errors.append(f"Digest mismatch for {fname}")

        report_dict = json.loads(zf.read("report.json").decode("utf-8"))
        claimed_hash = str(report_dict.get("report_hash", ""))
        recomputed_hash = compute_canonical_hash(report_dict)
        hash_match = bool(claimed_hash) and (recomputed_hash == claimed_hash)
        if not hash_match:
            errors.append(f"Canonical report hash mismatch (expected {claimed_hash}, got {recomputed_hash})")

        sig_valid: bool | None = None
        key_fp: str | None = None
        pinned = trusted_pubkey_pem is not None

        pub_bytes: bytes | None = None
        if isinstance(trusted_pubkey_pem, Path):
            pub_bytes = trusted_pubkey_pem.read_bytes()
        elif isinstance(trusted_pubkey_pem, bytes):
            pub_bytes = trusted_pubkey_pem
        elif "public_key.pem" in names:
            pub_bytes = zf.read("public_key.pem")

        sig_env = report_dict.get("signature")
        sig_b64: str | None = None
        if "report.sig" in names:
            sig_b64 = zf.read("report.sig").decode("ascii").strip()
        elif isinstance(sig_env, dict):
            sig_b64 = sig_env.get("value_b64")

        if sig_b64 is not None:
            if pub_bytes is None:
                sig_valid = False
                errors.append("Signature present but no public key available for verification")
            else:
                key_fp = Ed25519Signer.fingerprint_from_pem(pub_bytes)
                sig_valid = Ed25519Signer.verify_hash_signature(claimed_hash, sig_b64, pub_bytes)
                if not sig_valid:
                    errors.append("Ed25519 signature verification failed")
        elif pinned:
            sig_valid = False
            errors.append("Trusted public key provided, but bundle contains no signature")

    ok = hash_match and manifest_match and (sig_valid is not False)
    return BundleVerificationResult(
        ok=ok,
        hash_match=hash_match,
        manifest_match=manifest_match,
        signature_valid=sig_valid,
        trusted_key_pinned=pinned,
        report_hash=claimed_hash,
        case_id=report_dict.get("case", {}).get("id"),
        key_fingerprint=key_fp,
        errors=errors,
    )
