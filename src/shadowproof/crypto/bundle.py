"""Portable self-verifying .spbundle.zip exporter and offline verifier."""

from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
from typing import Any
import zipfile

from pydantic import BaseModel, Field

from shadowproof.crypto.canonical import compute_canonical_hash
from shadowproof.crypto.signing import Ed25519Signer

MAX_SPBUNDLE_FILES = 250
MAX_SPBUNDLE_UNCOMPRESSED_BYTES = 150 * 1024 * 1024
_READ_CHUNK_BYTES = 64 * 1024


def _read_zip_member_bounded(zf: zipfile.ZipFile, name: str, max_bytes: int) -> bytes:
    """Read a zip archive member in bounded chunks so zip bombs cannot exhaust RAM."""
    chunks: list[bytes] = []
    total = 0
    with zf.open(name, "r") as stream:
        while True:
            chunk = stream.read(_READ_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Bundle exceeds 150 MB uncompressed payload limit")
            chunks.append(chunk)
    return b"".join(chunks)


class BundleVerificationResult(BaseModel):
    ok: bool
    hash_match: bool
    manifest_match: bool
    signature_valid: bool | None = None
    trusted_key_pinned: bool = False
    report_hash: str
    case_id: str | None = None
    key_fingerprint: str | None = None
    errors: list[str] = Field(default_factory=list)


def _is_safe_archive_path(name: str) -> bool:
    if not name or "\\" in name or (len(name) > 1 and name[1] == ":"):
        return False
    p = PurePosixPath(name)
    return not p.is_absolute() and ".." not in p.parts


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
        used_names: set[str] = set()
        for ev_filename, f_path in evidence_paths.items():
            if f_path.exists():
                safe_name = ev_filename.replace("\\", "/").rsplit("/", 1)[-1] or f_path.name
                candidate = safe_name
                if candidate in used_names:
                    stem, dot, ext = safe_name.rpartition(".")
                    base = stem if dot else safe_name
                    suffix = f".{ext}" if dot else ""
                    idx = 2
                    while f"{base}_{idx}{suffix}" in used_names:
                        idx += 1
                    candidate = f"{base}_{idx}{suffix}"
                used_names.add(candidate)
                files_map[f"evidence/{candidate}"] = f_path.read_bytes()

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

    try:
        zf = zipfile.ZipFile(bundle_path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        return BundleVerificationResult(
            ok=False,
            hash_match=False,
            manifest_match=False,
            report_hash="",
            errors=[f"Invalid ZIP bundle: {exc}"],
        )

    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_SPBUNDLE_FILES:
            return BundleVerificationResult(
                ok=False,
                hash_match=False,
                manifest_match=False,
                report_hash="",
                errors=[f"Bundle exceeds maximum entry count ({MAX_SPBUNDLE_FILES})"],
            )

        names = {i.filename for i in infos}
        if "manifest.json" not in names or "report.json" not in names:
            return BundleVerificationResult(
                ok=False,
                hash_match=False,
                manifest_match=False,
                report_hash="",
                errors=["Missing manifest.json or report.json in bundle"],
            )

        for fname in names:
            if not _is_safe_archive_path(fname):
                return BundleVerificationResult(
                    ok=False,
                    hash_match=False,
                    manifest_match=False,
                    report_hash="",
                    errors=[f"Unsafe archive entry path: {fname}"],
                )

        cached_blobs: dict[str, bytes] = {}
        total_read = 0

        def _read_bounded(name: str) -> bytes:
            nonlocal total_read
            if name in cached_blobs:
                return cached_blobs[name]
            remaining = MAX_SPBUNDLE_UNCOMPRESSED_BYTES - total_read
            data = _read_zip_member_bounded(zf, name, remaining)
            total_read += len(data)
            cached_blobs[name] = data
            return data

        try:
            manifest = json.loads(_read_bounded("manifest.json").decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            return BundleVerificationResult(
                ok=False,
                hash_match=False,
                manifest_match=False,
                report_hash="",
                errors=[f"Invalid manifest.json: {exc}"],
            )

        manifest_files: dict[str, str] = manifest.get("files", {}) or {}
        manifest_match = True
        unmanifested = sorted(names - set(manifest_files.keys()) - {"manifest.json"})
        if unmanifested:
            manifest_match = False
            errors.append(f"Unmanifested extra entries in archive: {', '.join(unmanifested)}")

        for fname, expected_sha in manifest_files.items():
            if not _is_safe_archive_path(fname):
                manifest_match = False
                errors.append(f"Unsafe archive entry path: {fname}")
                continue
            if fname not in names:
                manifest_match = False
                errors.append(f"Missing archived file: {fname}")
                continue
            try:
                actual_sha = _sha256_bytes(_read_bounded(fname))
            except ValueError as exc:
                return BundleVerificationResult(
                    ok=False,
                    hash_match=False,
                    manifest_match=False,
                    report_hash="",
                    errors=[str(exc)],
                )
            if actual_sha != expected_sha:
                manifest_match = False
                errors.append(f"Digest mismatch for {fname}")

        try:
            report_bytes = _read_bounded("report.json")
            report_dict = json.loads(report_bytes.decode("utf-8"))
            claimed_hash = str(report_dict.get("report_hash", ""))
            recomputed_hash = compute_canonical_hash(report_dict)
            hash_match = bool(claimed_hash) and (recomputed_hash == claimed_hash)
            if not hash_match:
                errors.append(f"Canonical report hash mismatch (expected {claimed_hash}, got {recomputed_hash})")
        except (ValueError, UnicodeDecodeError) as exc:
            return BundleVerificationResult(
                ok=False,
                hash_match=False,
                manifest_match=manifest_match,
                report_hash="",
                errors=[f"Invalid report.json: {exc}"],
            )

        sig_valid: bool | None = None
        key_fp: str | None = None
        pinned = trusted_pubkey_pem is not None

        pub_bytes: bytes | None = None
        if isinstance(trusted_pubkey_pem, Path):
            try:
                pub_bytes = trusted_pubkey_pem.read_bytes()
            except OSError as exc:
                return BundleVerificationResult(
                    ok=False,
                    hash_match=hash_match,
                    manifest_match=manifest_match,
                    signature_valid=False,
                    trusted_key_pinned=True,
                    report_hash=claimed_hash,
                    case_id=report_dict.get("case", {}).get("id"),
                    errors=[f"Failed to read trusted public key: {exc}"],
                )
        elif isinstance(trusted_pubkey_pem, bytes):
            pub_bytes = trusted_pubkey_pem
        elif "public_key.pem" in names:
            try:
                pub_bytes = _read_bounded("public_key.pem")
            except ValueError as exc:
                return BundleVerificationResult(
                    ok=False,
                    hash_match=hash_match,
                    manifest_match=manifest_match,
                    report_hash=claimed_hash,
                    errors=[str(exc)],
                )

        sig_env = report_dict.get("signature")
        env_sig_b64 = sig_env.get("value_b64") if isinstance(sig_env, dict) else None
        file_sig_b64: str | None = None
        if "report.sig" in names:
            try:
                file_sig_b64 = _read_bounded("report.sig").decode("ascii").strip()
            except (UnicodeDecodeError, ValueError) as exc:
                sig_valid = False
                errors.append(f"Invalid report.sig encoding: {exc}")

        if file_sig_b64 is not None and env_sig_b64 is not None and file_sig_b64 != env_sig_b64:
            sig_valid = False
            errors.append("Signature mismatch between report.sig and report.json envelope")
        sig_b64: str | None = file_sig_b64 or env_sig_b64

        if sig_valid is not False and sig_b64 is not None:
            if pub_bytes is None:
                sig_valid = False
                errors.append("Signature present but no public key available for verification")
            else:
                try:
                    key_fp = Ed25519Signer.fingerprint_from_pem(pub_bytes)
                    sig_valid = Ed25519Signer.verify_hash_signature(claimed_hash, sig_b64, pub_bytes)
                except (ValueError, TypeError) as exc:
                    sig_valid = False
                    errors.append(f"Invalid public key or signature format: {exc}")
                if not sig_valid and not any("signature" in e.lower() for e in errors):
                    errors.append("Ed25519 signature verification failed")
        elif pinned and sig_b64 is None:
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
