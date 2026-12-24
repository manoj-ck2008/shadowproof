"""High-level Python SDK surface for SHADOWPROOF."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path, PurePosixPath
import stat
import tempfile
import uuid
import zipfile

from shadowproof.checks.duplicate import compute_dihedral_hashes
from shadowproof.checks.metadata import extract_exif
from shadowproof.checks.provenance import extract_c2pa_summary
from shadowproof.core.models import Case, CaseReport, Evidence, SlipFields
from shadowproof.core.pipeline import analyze_case
from shadowproof.core.profiles import load_profile
from shadowproof.core.store import CaseStore
from shadowproof.crypto.canonical import compute_canonical_hash
from shadowproof.observers.cache import compute_file_sha256
from shadowproof.observers.gemini import GeminiObserver
from shadowproof.observers.protocol import Observer

MAX_BUNDLE_FILES = 200
MAX_BUNDLE_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
_READ_CHUNK_BYTES = 64 * 1024

ALLOWED_CASE_JSON_FIELDS = frozenset({
    "name",
    "recycler",
    "plant_lat",
    "plant_lon",
    "plant_polygon_geojson",
    "capacity_t_per_month",
    "claimed_monthly_t",
    "claimed_bundle_t",
    "monthly_electricity_kwh",
    "process_type",
    "period",
    "timezone_iana",
})


def _safe_extract_zip(target: Path, extract_dir: Path) -> None:
    """Safely extract a zip bundle enforcing path containment, file count, symlink, and streaming byte caps."""
    resolved_root = extract_dir.resolve()
    total_bytes = 0
    file_count = 0
    with zipfile.ZipFile(target, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            raw_name = member.filename.replace("\\", "/")
            posix = PurePosixPath(raw_name)
            if posix.is_absolute() or ".." in posix.parts or (len(raw_name) > 1 and raw_name[1] == ":"):
                raise ValueError(f"Unsafe zip path: {member.filename}")
            unix_mode = member.external_attr >> 16
            if stat.S_ISLNK(unix_mode):
                raise ValueError(f"Symlink entry forbidden in zip archive: {member.filename}")
            dest = (resolved_root / raw_name).resolve()
            if not dest.is_relative_to(resolved_root):
                raise ValueError(f"Unsafe zip path escaping extraction directory: {member.filename}")
            file_count += 1
            if file_count > MAX_BUNDLE_FILES:
                raise ValueError(f"ZIP archive exceeds maximum file count ({MAX_BUNDLE_FILES})")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member.filename, "r") as src, open(dest, "wb") as out:
                while True:
                    chunk = src.read(_READ_CHUNK_BYTES)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > MAX_BUNDLE_UNCOMPRESSED_BYTES:
                        raise ValueError("ZIP archive exceeds 100 MB uncompressed limit")
                    out.write(chunk)


def _classify_evidence_kind(path: Path, sidecar_exists: bool) -> str:
    """Classify media file as slip or photo without misclassifying words like 'sunset.jpg'."""
    stem_upper = path.stem.upper()
    if sidecar_exists:
        return "slip"
    if len(stem_upper) >= 2 and stem_upper[0] == "S" and stem_upper[1:].lstrip("_-").isdigit():
        return "slip"
    if stem_upper.startswith(("SLIP", "WB_", "WEIGH")):
        return "slip"
    return "photo"


class ForensicEngine:
    """Ergonomic Python SDK wrapper around the SHADOWPROOF forensic screening pipeline."""

    def __init__(
        self,
        data_dir: Path | None = None,
        observer: Observer | None = None,
        offline_mode: bool = True,
    ):
        self.store = CaseStore(data_dir=data_dir)
        self.observer = observer or GeminiObserver(offline_mode=offline_mode)

    async def audit_case_async(self, case_id: str) -> CaseReport:
        """Run full forensic screening on an existing stored case."""
        return await analyze_case(case_id=case_id, store=self.store, observer=self.observer)

    def audit_case(self, case_id: str) -> CaseReport:
        """Synchronous wrapper safe inside both plain scripts and running event loops."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.audit_case_async(case_id))
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, self.audit_case_async(case_id)).result()

    def audit_directory(
        self,
        bundle_dir: Path,
        case_meta: dict | None = None,
        profile_id: str = "ewaste_cpcb_in",
    ) -> CaseReport:
        """Load a directory containing case.json + photos/slips and return CaseReport."""
        bundle_dir = Path(bundle_dir)
        if not bundle_dir.exists():
            raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

        profile = load_profile(profile_id, strict=True)
        meta: dict = {}
        case_json = bundle_dir / "case.json"
        if case_json.exists():
            with open(case_json, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for key, val in loaded.items():
                    if key in ALLOWED_CASE_JSON_FIELDS:
                        meta[key] = val
        if case_meta:
            meta.update(case_meta)

        case_id = meta.get("id") or f"sdk_{uuid.uuid4().hex[:8]}"
        meta["id"] = case_id
        meta.setdefault("name", bundle_dir.name)
        meta.setdefault("recycler", "Unspecified Facility")
        meta.setdefault("plant_lat", 0.0)
        meta.setdefault("plant_lon", 0.0)
        meta.setdefault("capacity_t_per_month", 0.0)
        meta.setdefault("claimed_monthly_t", 0.0)
        meta.setdefault("claimed_bundle_t", 0.0)
        meta.setdefault("period", datetime.now(timezone.utc).strftime("%Y-%m"))
        meta["profile_id"] = load_profile(profile.profile_id, strict=True).profile_id
        meta["origin"] = "user"
        meta["demo_key"] = None
        meta.setdefault("created_at", datetime.now(timezone.utc).isoformat())

        case_obj = Case.model_validate(meta)
        self.store.save_case(case_obj)

        fallback_tz = case_obj.timezone_iana or profile.default_timezone
        evidence_list: list[Evidence] = []
        for p in sorted(bundle_dir.glob("*.*")):
            if p.name == "case.json" or p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            ev_id = p.stem
            sidecar = p.with_suffix(".json")
            kind = _classify_evidence_kind(p, sidecar.exists())
            file_bytes = p.read_bytes()
            saved = self.store.save_file(case_id, ev_id, p.suffix.lower(), file_bytes)
            sha = compute_file_sha256(saved)
            exif_info = extract_exif(saved, fallback_tz=fallback_tz) if kind == "photo" else None
            c2pa_info = extract_c2pa_summary(saved) if kind == "photo" else None
            dihedral_vals, dhash_val = compute_dihedral_hashes(saved) if kind == "photo" else (None, None)
            phash = dihedral_vals[0] if dihedral_vals else None
            phash_m = dihedral_vals[4] if dihedral_vals else None
            slip_fields = None
            slip_source = None
            if kind == "slip" and sidecar.exists():
                with open(sidecar, "r", encoding="utf-8") as sf:
                    slip_fields = SlipFields.model_validate(json.load(sf))
                    slip_source = "sidecar"
            evidence_list.append(
                Evidence(
                    id=ev_id,
                    case_id=case_id,
                    kind=kind,  # type: ignore[arg-type]
                    filename=p.name,
                    sha256=sha,
                    phash=phash,
                    phash_mirror=phash_m,
                    dihedral_hashes=dihedral_vals,
                    dhash=dhash_val,
                    exif=exif_info,
                    slip=slip_fields,
                    slip_source=slip_source,  # type: ignore[arg-type]
                    c2pa=c2pa_info,
                )
            )

        self.store.save_evidence_list(case_id, evidence_list)
        return self.audit_case(case_id)


def audit_directory(
    path: Path | str,
    offline: bool = True,
    profile_id: str = "ewaste_cpcb_in",
) -> CaseReport:
    """Audit a directory or .zip claim bundle using an isolated temporary store."""
    target = Path(path)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        engine = ForensicEngine(data_dir=tmp_path / "data", offline_mode=offline)
        if target.is_file() and target.suffix.lower() == ".zip":
            extract_dir = tmp_path / "unzipped"
            extract_dir.mkdir(parents=True, exist_ok=True)
            _safe_extract_zip(target, extract_dir)
            target_dir = extract_dir
            if not (extract_dir / "case.json").exists():
                subdirs = [d for d in extract_dir.iterdir() if d.is_dir() and d.name != "__MACOSX"]
                if len(subdirs) == 1:
                    target_dir = subdirs[0]
            return engine.audit_directory(target_dir, profile_id=profile_id)
        return engine.audit_directory(target, profile_id=profile_id)


def verify_bundle(report_or_bundle: Path | str, trusted_pubkey_pem: Path | str | None = None) -> dict:
    """Verify a JSON CaseReport file or .spbundle.zip archive."""
    target = Path(report_or_bundle)
    if not target.exists():
        return {"ok": False, "status": "NOT_FOUND", "report_hash": "", "errors": [f"File not found: {target}"]}
    if target.suffix.lower() == ".json":
        try:
            with open(target, "r", encoding="utf-8") as f:
                data = json.load(f)
            expected = str(data.get("report_hash", ""))
            recomputed = compute_canonical_hash(data)
            hash_ok = bool(expected) and (recomputed == expected)
            errors: list[str] = [] if hash_ok else [f"Canonical hash mismatch: expected {expected}, got {recomputed}"]
            sig_valid: bool | None = None
            key_fp: str | None = None
            pinned = trusted_pubkey_pem is not None
            if trusted_pubkey_pem is not None:
                from shadowproof.crypto.signing import Ed25519Signer

                pub_bytes = Path(trusted_pubkey_pem).read_bytes()
                sig_env = data.get("signature")
                sig_b64 = sig_env.get("value_b64") if isinstance(sig_env, dict) else None
                if not sig_b64:
                    sig_valid = False
                    errors.append("Trusted public key provided, but report JSON contains no signature")
                else:
                    key_fp = Ed25519Signer.fingerprint_from_pem(pub_bytes)
                    sig_valid = Ed25519Signer.verify_hash_signature(expected, str(sig_b64), pub_bytes)
                    if not sig_valid:
                        errors.append("Ed25519 signature verification failed")
            ok = hash_ok and (sig_valid is not False)
            return {
                "ok": ok,
                "status": "MATCH" if ok else "MISMATCH",
                "hash_match": hash_ok,
                "signature_valid": sig_valid,
                "trusted_key_pinned": pinned,
                "key_fingerprint": key_fp,
                "report_hash": expected,
                "errors": errors,
            }
        except (ValueError, OSError) as exc:
            return {"ok": False, "status": "INVALID", "report_hash": "", "errors": [str(exc)]}

    from shadowproof.crypto.bundle import verify_spbundle
    res = verify_spbundle(target, trusted_pubkey_pem=Path(trusted_pubkey_pem) if trusted_pubkey_pem else None)
    return res.model_dump(mode="json")
