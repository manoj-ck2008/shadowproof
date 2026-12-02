"""High-level Python SDK surface for SHADOWPROOF."""

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import uuid
import zipfile

from shadowproof.checks.duplicate import compute_dihedral_hashes
from shadowproof.checks.metadata import extract_exif
from shadowproof.core.models import Case, CaseReport, Evidence, SlipFields
from shadowproof.core.pipeline import analyze_case
from shadowproof.core.store import CaseStore
from shadowproof.observers.cache import compute_file_sha256
from shadowproof.observers.gemini import GeminiObserver
from shadowproof.observers.protocol import Observer
from shadowproof.report.verify import verify_report_integrity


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
        """Synchronous wrapper for audit_case_async."""
        return asyncio.run(self.audit_case_async(case_id))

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

        meta = dict(case_meta or {})
        case_json = bundle_dir / "case.json"
        if case_json.exists():
            with open(case_json, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            loaded.update(meta)
            meta = loaded

        case_id = meta.get("id") or f"sdk_{uuid.uuid4().hex[:8]}"
        meta["id"] = case_id
        meta.setdefault("name", bundle_dir.name)
        meta.setdefault("recycler", "Unspecified Facility")
        meta.setdefault("plant_lat", 13.0287)
        meta.setdefault("plant_lon", 77.5199)
        meta.setdefault("capacity_t_per_month", 500.0)
        meta.setdefault("claimed_monthly_t", 0.0)
        meta.setdefault("claimed_bundle_t", 0.0)
        meta.setdefault("period", datetime.now(timezone.utc).strftime("%Y-%m"))
        meta.setdefault("profile_id", profile_id)
        meta.setdefault("origin", "user")
        meta.setdefault("created_at", datetime.now(timezone.utc).isoformat())

        case_obj = Case.model_validate(meta)
        self.store.save_case(case_obj)

        evidence_list: list[Evidence] = []
        for p in sorted(bundle_dir.glob("*.*")):
            if p.name == "case.json" or p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            ev_id = p.stem
            is_slip = ev_id.upper().startswith("S")
            kind = "slip" if is_slip else "photo"
            file_bytes = p.read_bytes()
            saved = self.store.save_file(case_id, ev_id, p.suffix.lower(), file_bytes)
            sha = compute_file_sha256(saved)
            exif_info = extract_exif(saved) if kind == "photo" else None
            dihedral_vals, dhash_val = compute_dihedral_hashes(saved) if kind == "photo" else (None, None)
            phash = dihedral_vals[0] if dihedral_vals else None
            phash_m = dihedral_vals[4] if dihedral_vals else None
            slip_fields = None
            slip_source = None
            sidecar = p.with_suffix(".json")
            if is_slip and sidecar.exists():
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
            with zipfile.ZipFile(target, "r") as zf:
                for member in zf.infolist():
                    dest = (extract_dir / member.filename).resolve()
                    if not str(dest).startswith(str(extract_dir.resolve())):
                        raise ValueError(f"Unsafe zip path: {member.filename}")
                zf.extractall(extract_dir)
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
    if target.suffix.lower() == ".json":
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        expected = data.get("report_hash", "")
        ok, status = verify_report_integrity(data, expected)
        return {"ok": ok, "status": status, "report_hash": expected}

    from shadowproof.crypto.bundle import verify_spbundle
    res = verify_spbundle(target, trusted_pubkey_pem=Path(trusted_pubkey_pem) if trusted_pubkey_pem else None)
    return res.model_dump(mode="json")
