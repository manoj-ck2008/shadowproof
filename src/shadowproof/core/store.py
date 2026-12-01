"""Storage management for cases, evidence, files, thumbnails, and duplicate pool."""

import asyncio
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import shutil
from typing import Any
import uuid

from PIL import Image, ImageOps

from shadowproof.core.models import Case, Evidence, SlipFields
from shadowproof.core.paths import get_root_dir
from shadowproof.checks.duplicate import compute_dihedral_hashes, compute_image_phashes
from shadowproof.checks.metadata import extract_exif
from shadowproof.observers.cache import compute_file_sha256


def atomic_write_json(file_path: Path, data: Any) -> None:
    """Write JSON data atomically using a temporary file."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = file_path.with_name(f"{file_path.name}.{uuid.uuid4().hex}.tmp")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    temp_path.replace(file_path)


class CaseStore:
    """File-backed persistence store for claims, evidence assets, and duplicate pool."""

    def __init__(self, data_dir: Path | None = None, demo_dir: Path | None = None):
        root_dir = get_root_dir()
        self.data_dir = data_dir or (root_dir / "data")
        self.demo_dir = demo_dir or (root_dir / "demo_data")
        self.cases_dir = self.data_dir / "cases"
        self.reports_dir = self.data_dir / "reports"
        self.pool_file = self.data_dir / "pool.json"
        self._locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()

        self.cases_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self._init_pool()

    def _init_pool(self) -> None:
        if not self.pool_file.exists():
            seed_pool = self.demo_dir / "pool.json"
            if seed_pool.exists():
                shutil.copy2(seed_pool, self.pool_file)
            else:
                with open(self.pool_file, "w", encoding="utf-8") as f:
                    json.dump([], f)

    def get_lock(self, case_id: str) -> asyncio.Lock:
        if case_id not in self._locks:
            self._locks[case_id] = asyncio.Lock()
        return self._locks[case_id]

    def case_folder(self, case_id: str) -> Path:
        return self.cases_dir / case_id

    def save_case(self, case: Case) -> None:
        c_dir = self.case_folder(case.id)
        c_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_json(c_dir / "case.json", case.model_dump(mode="json"))

    def get_case(self, case_id: str) -> Case | None:
        c_path = self.case_folder(case_id) / "case.json"
        if not c_path.exists():
            return None
        with open(c_path, "r", encoding="utf-8") as f:
            return Case.model_validate(json.load(f))

    def list_cases(self) -> list[Case]:
        cases: list[Case] = []
        if not self.cases_dir.exists():
            return cases
        for d in sorted(self.cases_dir.iterdir()):
            c_path = d / "case.json"
            if c_path.exists():
                try:
                    with open(c_path, "r", encoding="utf-8") as f:
                        cases.append(Case.model_validate(json.load(f)))
                except Exception:
                    pass
        return cases

    def save_evidence_list(self, case_id: str, evidence_list: list[Evidence]) -> None:
        c_dir = self.case_folder(case_id)
        data = [e.model_dump(mode="json") for e in evidence_list]
        atomic_write_json(c_dir / "evidence.json", data)

    def get_evidence_list(self, case_id: str) -> list[Evidence]:
        e_path = self.case_folder(case_id) / "evidence.json"
        if not e_path.exists():
            return []
        with open(e_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
            return [Evidence.model_validate(item) for item in raw]

    def save_file(self, case_id: str, evidence_id: str, ext: str, file_bytes: bytes) -> Path:
        c_dir = self.case_folder(case_id)
        files_dir = c_dir / "files"
        files_dir.mkdir(parents=True, exist_ok=True)
        dest = files_dir / f"{evidence_id}{ext}"
        with open(dest, "wb") as f:
            f.write(file_bytes)

        thumbs_dir = c_dir / "thumbs"
        thumbs_dir.mkdir(parents=True, exist_ok=True)
        thumb_dest = thumbs_dir / f"{evidence_id}.jpg"
        try:
            with Image.open(io.BytesIO(file_bytes)) as img:
                img_rgb = ImageOps.exif_transpose(img).convert("RGB")
                img_rgb.thumbnail((640, 640), Image.Resampling.LANCZOS)
                img_rgb.save(thumb_dest, format="JPEG", quality=85)
        except Exception:
            pass

        return dest

    def get_file_path(self, case_id: str, evidence_id: str) -> Path | None:
        files_dir = self.case_folder(case_id) / "files"
        for p in files_dir.glob(f"{evidence_id}.*"):
            if p.suffix.lower() != ".json":
                return p
        return None

    def get_thumbnail_path(self, case_id: str, evidence_id: str) -> Path | None:
        thumb_path = self.case_folder(case_id) / "thumbs" / f"{evidence_id}.jpg"
        if thumb_path.exists():
            return thumb_path
        return self.get_file_path(case_id, evidence_id)

    def save_report(self, case_id: str, report_data: dict[str, Any], report_hash: str) -> None:
        c_dir = self.case_folder(case_id)
        atomic_write_json(c_dir / "report.json", report_data)
        report_store_path = self.reports_dir / f"{report_hash}.json"
        atomic_write_json(report_store_path, report_data)

    def get_report(self, case_id: str) -> dict[str, Any] | None:
        c_path = self.case_folder(case_id) / "report.json"
        if not c_path.exists():
            return None
        with open(c_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_report_by_hash(self, report_hash: str) -> dict[str, Any] | None:
        if not report_hash or any(c in report_hash for c in ("/", "\\", "..")):
            return None
        r_path = self.reports_dir / f"{report_hash}.json"
        if not r_path.exists():
            return None
        with open(r_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_pool(self) -> list[dict[str, Any]]:
        if not self.pool_file.exists():
            return []
        try:
            with open(self.pool_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    async def append_to_pool(self, new_entries: list[dict[str, Any]]) -> None:
        async with self._global_lock:
            current = self.get_pool()
            new_case_ids = {e["case_id"] for e in new_entries if "case_id" in e}
            filtered = [e for e in current if e.get("case_id") not in new_case_ids]
            filtered.extend(new_entries)
            atomic_write_json(self.pool_file, filtered)

    def create_case_from_demo(self, demo_key: str) -> str:
        """Create a fresh isolated case from committed demo data."""
        src_dir = self.demo_dir / demo_key
        if not src_dir.exists():
            raise FileNotFoundError(f"Demo directory {demo_key} not found")

        unique_suffix = uuid.uuid4().hex[:6]
        case_id = f"demo_{demo_key}_{unique_suffix}"
        dest_dir = self.case_folder(case_id)
        dest_dir.mkdir(parents=True, exist_ok=True)

        with open(src_dir / "case.json", "r", encoding="utf-8") as f:
            meta = json.load(f)
        meta["id"] = case_id
        meta["demo_key"] = demo_key
        meta["origin"] = "demo"
        meta["created_at"] = datetime.now(timezone.utc).isoformat()
        case_obj = Case.model_validate(meta)
        self.save_case(case_obj)

        files_dir = dest_dir / "files"
        thumbs_dir = dest_dir / "thumbs"
        files_dir.mkdir(parents=True, exist_ok=True)
        thumbs_dir.mkdir(parents=True, exist_ok=True)

        evidence_list: list[Evidence] = []

        for p in sorted(src_dir.glob("*.*")):
            if p.name == "case.json":
                continue
            if p.suffix.lower() == ".json":
                shutil.copy2(p, files_dir / p.name)
                continue

            ev_id = p.stem
            is_photo = p.name[0].upper() in ("P", "A", "B", "C")
            kind = "photo" if is_photo else "slip"

            dest_file = files_dir / p.name
            shutil.copy2(p, dest_file)

            try:
                with Image.open(dest_file) as img:
                    img_rgb = ImageOps.exif_transpose(img).convert("RGB")
                    img_rgb.thumbnail((640, 640), Image.Resampling.LANCZOS)
                    img_rgb.save(thumbs_dir / f"{ev_id}.jpg", format="JPEG", quality=85)
            except Exception:
                pass

            file_sha = compute_file_sha256(dest_file)
            exif_info = None
            phash_val, phash_m_val = None, None
            dihedral_vals, dhash_val = None, None
            slip_fields = None
            slip_source = None

            if kind == "photo":
                exif_info = extract_exif(dest_file)
                dihedral_vals, dhash_val = compute_dihedral_hashes(dest_file)
                phash_val, phash_m_val = dihedral_vals[0], dihedral_vals[4]
            else:
                sidecar_path = src_dir / f"{ev_id}.json"
                if sidecar_path.exists():
                    with open(sidecar_path, "r", encoding="utf-8") as f:
                        slip_fields = SlipFields.model_validate(json.load(f))
                        slip_source = "sidecar"

            evidence_list.append(
                Evidence(
                    id=ev_id,
                    case_id=case_id,
                    kind=kind,
                    filename=p.name,
                    sha256=file_sha,
                    phash=phash_val,
                    phash_mirror=phash_m_val,
                    dihedral_hashes=dihedral_vals,
                    dhash=dhash_val,
                    exif=exif_info,
                    slip=slip_fields,
                    slip_source=slip_source,
                )
            )

        self.save_evidence_list(case_id, evidence_list)
        return case_id
