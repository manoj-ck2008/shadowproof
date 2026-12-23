"""SQLite WAL repository implementation with content-addressed blob storage."""

import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import threading
from typing import Any
import uuid

from shadowproof.checks.duplicate import compute_dihedral_hashes
from shadowproof.checks.metadata import extract_exif
from shadowproof.checks.provenance import extract_c2pa_summary
from shadowproof.core.models import Case, Evidence, ExifInfo, SlipFields
from shadowproof.core.paths import get_root_dir
from shadowproof.storage.blobs import ContentAddressedBlobStore
from shadowproof.storage.migrations import apply_migrations


def _phash_mi_chunks(hex_hash: str | None) -> tuple[int | None, int | None, int | None, int | None]:
    if not hex_hash:
        return None, None, None, None
    try:
        val = int(hex_hash, 16)
        return (
            (val >> 48) & 0xFFFF,
            (val >> 32) & 0xFFFF,
            (val >> 16) & 0xFFFF,
            val & 0xFFFF,
        )
    except ValueError:
        return None, None, None, None


class SQLiteCaseRepository:
    """Thread-safe SQLite WAL repository implementing CaseRepository."""

    def __init__(self, data_dir: Path | None = None, demo_dir: Path | None = None):
        root_dir = get_root_dir()
        self.data_dir = data_dir or (root_dir / "data")
        self.demo_dir = demo_dir or (root_dir / "demo_data")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "shadowproof.db"
        self.blobs = ContentAddressedBlobStore(self.data_dir)
        self._db_lock = threading.RLock()
        self._locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()
        self._pending_paths: dict[tuple[str, str], tuple[Path, Path | None]] = {}

        with self._connect() as conn:
            apply_migrations(conn)
            self._seed_pool_idempotent(conn)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=5000;")
        try:
            yield conn
        finally:
            conn.close()

    def _seed_pool_idempotent(self, conn: sqlite3.Connection) -> None:
        seed_pool = self.demo_dir / "pool.json"
        if not seed_pool.exists():
            return
        with self._db_lock:
            try:
                entries = json.loads(seed_pool.read_text(encoding="utf-8"))
            except Exception:
                return
            existing_count = conn.execute(
                "SELECT COUNT(*) FROM phash_index WHERE origin = 'seed'"
            ).fetchone()[0]
            if existing_count == len(entries) and existing_count > 0:
                return
            conn.execute("DELETE FROM phash_index WHERE origin = 'seed'")
            for e in entries:
                dihedral = e.get("dihedral_hashes") or []
                d = [dihedral[i] if i < len(dihedral) else None for i in range(8)]
                p0 = e.get("phash") or d[0]
                if not p0:
                    continue
                p4 = e.get("phash_mirror") or d[4]
                c0, c1, c2, c3 = _phash_mi_chunks(p0)
                conn.execute(
                    """
                    INSERT INTO phash_index (
                        case_id, evidence_id, origin,
                        phash_d0, phash_d1, phash_d2, phash_d3,
                        phash_d4, phash_d5, phash_d6, phash_d7,
                        dhash_d0, mi_chunk_0, mi_chunk_1, mi_chunk_2, mi_chunk_3, taken_local
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        e.get("case_id", "seed"),
                        e.get("evidence_id", "P_HIST_01"),
                        "seed",
                        p0, d[1], d[2], d[3],
                        p4, d[5], d[6], d[7],
                        e.get("dhash"),
                        c0, c1, c2, c3,
                        e.get("taken_local"),
                    ),
                )
            conn.commit()

    def get_lock(self, case_id: str) -> asyncio.Lock:
        if case_id not in self._locks:
            self._locks[case_id] = asyncio.Lock()
        return self._locks[case_id]

    def save_case(self, case: Case) -> None:
        with self._db_lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cases (
                    id, name, recycler, profile_id, plant_lat, plant_lon,
                    plant_polygon_geojson, capacity_t_per_month, claimed_monthly_t,
                    claimed_bundle_t, monthly_electricity_kwh, process_type, period,
                    timezone_iana, synthetic, origin, demo_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    recycler=excluded.recycler,
                    profile_id=excluded.profile_id,
                    plant_lat=excluded.plant_lat,
                    plant_lon=excluded.plant_lon,
                    plant_polygon_geojson=excluded.plant_polygon_geojson,
                    capacity_t_per_month=excluded.capacity_t_per_month,
                    claimed_monthly_t=excluded.claimed_monthly_t,
                    claimed_bundle_t=excluded.claimed_bundle_t,
                    monthly_electricity_kwh=excluded.monthly_electricity_kwh,
                    process_type=excluded.process_type,
                    period=excluded.period,
                    timezone_iana=excluded.timezone_iana
                """,
                (
                    case.id,
                    case.name,
                    case.recycler,
                    case.profile_id,
                    case.plant_lat,
                    case.plant_lon,
                    json.dumps(case.plant_polygon_geojson) if case.plant_polygon_geojson else None,
                    case.capacity_t_per_month,
                    case.claimed_monthly_t,
                    case.claimed_bundle_t,
                    case.monthly_electricity_kwh,
                    case.process_type,
                    case.period,
                    case.timezone_iana,
                    1 if case.synthetic else 0,
                    case.origin,
                    case.demo_key,
                    case.created_at.isoformat(),
                ),
            )
            conn.commit()

    def _row_to_case(self, row: sqlite3.Row) -> Case:
        poly = json.loads(row["plant_polygon_geojson"]) if row["plant_polygon_geojson"] else None
        return Case(
            id=row["id"],
            name=row["name"],
            recycler=row["recycler"],
            profile_id=row["profile_id"],
            plant_lat=row["plant_lat"],
            plant_lon=row["plant_lon"],
            plant_polygon_geojson=poly,
            capacity_t_per_month=row["capacity_t_per_month"],
            claimed_monthly_t=row["claimed_monthly_t"],
            claimed_bundle_t=row["claimed_bundle_t"],
            monthly_electricity_kwh=row["monthly_electricity_kwh"],
            process_type=row["process_type"],
            period=row["period"],
            timezone_iana=row["timezone_iana"],
            synthetic=bool(row["synthetic"]),
            origin=row["origin"],
            demo_key=row["demo_key"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def get_case(self, case_id: str) -> Case | None:
        with self._db_lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
            return self._row_to_case(row) if row else None

    def list_cases(self) -> list[Case]:
        with self._db_lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM cases ORDER BY created_at DESC").fetchall()
            return [self._row_to_case(r) for r in rows]

    def save_evidence_list(self, case_id: str, evidence_list: list[Evidence]) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._db_lock, self._connect() as conn:
            for ev in evidence_list:
                ext = Path(ev.filename).suffix or ".jpg"
                blob_p = self.blobs.get_blob_path(ev.sha256, ext)
                thumb_p = self.blobs.get_thumbnail_path(ev.sha256)
                pending = self._pending_paths.get((case_id, ev.id))
                if pending is not None:
                    if blob_p is None:
                        blob_p = pending[0]
                    if thumb_p is None:
                        thumb_p = pending[1]
                conn.execute(
                    """
                    INSERT INTO evidence (
                        id, case_id, kind, role, filename, sha256,
                        blob_path, thumb_path, exif_json, slip_json,
                        slip_source, c2pa_json, phash, phash_mirror,
                        dihedral_hashes_json, dhash, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(case_id, id) DO UPDATE SET
                        kind=excluded.kind,
                        role=excluded.role,
                        filename=excluded.filename,
                        sha256=excluded.sha256,
                        blob_path=COALESCE(excluded.blob_path, evidence.blob_path),
                        thumb_path=COALESCE(excluded.thumb_path, evidence.thumb_path),
                        exif_json=excluded.exif_json,
                        slip_json=excluded.slip_json,
                        slip_source=excluded.slip_source,
                        c2pa_json=excluded.c2pa_json,
                        phash=excluded.phash,
                        phash_mirror=excluded.phash_mirror,
                        dihedral_hashes_json=excluded.dihedral_hashes_json,
                        dhash=excluded.dhash
                    """,
                    (
                        ev.id,
                        case_id,
                        ev.kind,
                        ev.role,
                        ev.filename,
                        ev.sha256,
                        str(blob_p) if blob_p else None,
                        str(thumb_p) if thumb_p else None,
                        ev.exif.model_dump_json() if ev.exif else None,
                        ev.slip.model_dump_json() if ev.slip else None,
                        ev.slip_source,
                        json.dumps(ev.c2pa) if ev.c2pa else None,
                        ev.phash,
                        ev.phash_mirror,
                        json.dumps(ev.dihedral_hashes) if ev.dihedral_hashes else None,
                        ev.dhash,
                        now_iso,
                    ),
                )
            conn.commit()

    def get_evidence_list(self, case_id: str) -> list[Evidence]:
        with self._db_lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM evidence WHERE case_id = ? ORDER BY id ASC",
                (case_id,),
            ).fetchall()
            out: list[Evidence] = []
            for r in rows:
                out.append(
                    Evidence(
                        id=r["id"],
                        case_id=r["case_id"],
                        kind=r["kind"],
                        role=r["role"],
                        filename=r["filename"],
                        sha256=r["sha256"],
                        phash=r["phash"],
                        phash_mirror=r["phash_mirror"],
                        dihedral_hashes=json.loads(r["dihedral_hashes_json"]) if r["dihedral_hashes_json"] else None,
                        dhash=r["dhash"],
                        exif=ExifInfo.model_validate_json(r["exif_json"]) if r["exif_json"] else None,
                        slip=SlipFields.model_validate_json(r["slip_json"]) if r["slip_json"] else None,
                        slip_source=r["slip_source"],
                        c2pa=json.loads(r["c2pa_json"]) if r["c2pa_json"] else None,
                    )
                )
            return out

    def save_file(self, case_id: str, evidence_id: str, ext: str, file_bytes: bytes) -> Path:
        """Persist raw bytes strictly once in the content-addressed blob store plus a 640px thumbnail."""
        sha, blob_path = self.blobs.put_blob(file_bytes, ext)
        thumb_path = self.blobs.put_thumbnail(sha, file_bytes)
        self._pending_paths[(case_id, evidence_id)] = (blob_path, thumb_path)
        return blob_path

    def get_file_path(self, case_id: str, evidence_id: str) -> Path | None:
        with self._db_lock, self._connect() as conn:
            row = conn.execute(
                "SELECT blob_path, sha256, filename FROM evidence WHERE case_id = ? AND id = ?",
                (case_id, evidence_id),
            ).fetchone()
            if row:
                if row["blob_path"]:
                    p = Path(row["blob_path"])
                    if p.exists():
                        return p
                ext = Path(row["filename"]).suffix
                p_blob = self.blobs.get_blob_path(row["sha256"], ext)
                if p_blob:
                    return p_blob
        files_dir = self.data_dir / "cases" / case_id / "files"
        if files_dir.exists():
            for p in files_dir.glob(f"{evidence_id}.*"):
                if p.suffix.lower() != ".json":
                    return p
        return None

    def get_thumbnail_path(self, case_id: str, evidence_id: str) -> Path | None:
        with self._db_lock, self._connect() as conn:
            row = conn.execute(
                "SELECT thumb_path, sha256 FROM evidence WHERE case_id = ? AND id = ?",
                (case_id, evidence_id),
            ).fetchone()
            if row:
                if row["thumb_path"]:
                    p = Path(row["thumb_path"])
                    if p.exists():
                        return p
                p_thumb = self.blobs.get_thumbnail_path(row["sha256"])
                if p_thumb:
                    return p_thumb
        return self.get_file_path(case_id, evidence_id)

    def save_report(
        self,
        case_id: str,
        report_data: dict[str, Any],
        report_hash: str,
        triage_score: int | None = None,
    ) -> None:
        sig = report_data.get("signature") or {}
        score_val = int(triage_score) if triage_score is not None else int(report_data.get("triage_score", 0))
        with self._db_lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reports (
                    report_hash, case_id, canon_version, band,
                    material_inconsistencies, warnings, triage_score,
                    ed25519_sig, key_fingerprint, report_json, generated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(report_hash) DO UPDATE SET
                    triage_score=excluded.triage_score,
                    report_json=excluded.report_json,
                    ed25519_sig=excluded.ed25519_sig,
                    key_fingerprint=excluded.key_fingerprint
                """,
                (
                    report_hash,
                    case_id,
                    report_data.get("canon_version"),
                    report_data.get("band", "LOW"),
                    int(report_data.get("material_inconsistencies", 0)),
                    int(report_data.get("warnings", 0)),
                    score_val,
                    sig.get("value_b64") if isinstance(sig, dict) else None,
                    sig.get("key_fingerprint") if isinstance(sig, dict) else None,
                    json.dumps(report_data, ensure_ascii=False),
                    str(report_data.get("generated_at", datetime.now(timezone.utc).isoformat())),
                ),
            )
            conn.commit()

    def get_latest_report_meta(self, case_id: str) -> dict[str, Any] | None:
        with self._db_lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT report_hash, band, material_inconsistencies, warnings, triage_score, generated_at
                FROM reports WHERE case_id = ? ORDER BY generated_at DESC LIMIT 1
                """,
                (case_id,),
            ).fetchone()
            return dict(row) if row else None

    def get_report(self, case_id: str) -> dict[str, Any] | None:
        with self._db_lock, self._connect() as conn:
            row = conn.execute(
                "SELECT report_json FROM reports WHERE case_id = ? ORDER BY generated_at DESC LIMIT 1",
                (case_id,),
            ).fetchone()
            return json.loads(row["report_json"]) if row else None

    def get_report_by_hash(self, report_hash: str) -> dict[str, Any] | None:
        if not report_hash or any(c in report_hash for c in ("/", "\\", "..")):
            return None
        with self._db_lock, self._connect() as conn:
            row = conn.execute(
                "SELECT report_json FROM reports WHERE report_hash = ?",
                (report_hash,),
            ).fetchone()
            return json.loads(row["report_json"]) if row else None

    def get_pool(self) -> list[dict[str, Any]]:
        with self._db_lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM phash_index").fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                dihedral = [
                    r[f"phash_d{i}"] for i in range(8) if r[f"phash_d{i}"] is not None
                ]
                out.append(
                    {
                        "case_id": r["case_id"],
                        "evidence_id": r["evidence_id"],
                        "origin": r["origin"],
                        "phash": r["phash_d0"],
                        "phash_mirror": r["phash_d4"],
                        "dihedral_hashes": dihedral,
                        "dhash": r["dhash_d0"],
                        "taken_local": r["taken_local"],
                    }
                )
            return out

    async def append_to_pool(self, new_entries: list[dict[str, Any]]) -> None:
        async with self._global_lock:
            with self._db_lock, self._connect() as conn:
                new_case_ids = {e["case_id"] for e in new_entries if "case_id" in e}
                for cid in new_case_ids:
                    conn.execute("DELETE FROM phash_index WHERE case_id = ? AND origin != 'seed'", (cid,))
                for e in new_entries:
                    if e.get("origin") == "demo":
                        continue
                    dihedral = e.get("dihedral_hashes") or []
                    d = [dihedral[i] if i < len(dihedral) else None for i in range(8)]
                    p0 = e.get("phash") or d[0]
                    if not p0:
                        continue
                    p4 = e.get("phash_mirror") or d[4]
                    c0, c1, c2, c3 = _phash_mi_chunks(p0)
                    conn.execute(
                        """
                        INSERT INTO phash_index (
                            case_id, evidence_id, origin,
                            phash_d0, phash_d1, phash_d2, phash_d3,
                            phash_d4, phash_d5, phash_d6, phash_d7,
                            dhash_d0, mi_chunk_0, mi_chunk_1, mi_chunk_2, mi_chunk_3, taken_local
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            e["case_id"],
                            e["evidence_id"],
                            e.get("origin", "user"),
                            p0, d[1], d[2], d[3],
                            p4, d[5], d[6], d[7],
                            e.get("dhash"),
                            c0, c1, c2, c3,
                            e.get("taken_local"),
                        ),
                    )
                conn.commit()

    def register_slips(self, case_id: str, origin: str, entries: list[dict[str, Any]]) -> None:
        if origin == "demo":
            return
        with self._db_lock, self._connect() as conn:
            conn.execute("DELETE FROM slip_registry WHERE case_id = ?", (case_id,))
            for e in entries:
                if not e.get("slip_no_norm"):
                    continue
                conn.execute(
                    """
                    INSERT INTO slip_registry (
                        case_id, evidence_id, slip_no_norm, vehicle_no_norm,
                        slip_date, gross_kg, tare_kg, net_kg, origin
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        case_id,
                        e["evidence_id"],
                        e["slip_no_norm"],
                        e.get("vehicle_no_norm"),
                        e.get("slip_date"),
                        e.get("gross_kg"),
                        e.get("tare_kg"),
                        e.get("net_kg"),
                        origin,
                    ),
                )
            conn.commit()

    def find_slip_conflicts(self, slip_no_norm: str, exclude_case_id: str) -> list[dict[str, Any]]:
        if not slip_no_norm:
            return []
        with self._db_lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM slip_registry WHERE slip_no_norm = ? AND case_id != ?",
                (slip_no_norm, exclude_case_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_pool_path_map(self) -> dict[tuple[str, str], Path]:
        """Resolve local filesystem paths for historical pool items so ORB RANSAC can verify them."""
        out: dict[tuple[str, str], Path] = {}
        seed_img = self.demo_dir / "pool_orig.jpg"
        with self._db_lock, self._connect() as conn:
            seed_rows = conn.execute(
                "SELECT case_id, evidence_id FROM phash_index WHERE origin = 'seed'"
            ).fetchall()
            if seed_img.exists():
                for r in seed_rows:
                    out[(str(r["case_id"]), str(r["evidence_id"]))] = seed_img
            ev_rows = conn.execute(
                "SELECT case_id, id, blob_path, sha256, filename FROM evidence WHERE kind = 'photo'"
            ).fetchall()
            for r in ev_rows:
                p = Path(r["blob_path"]) if r["blob_path"] else None
                if p and p.exists():
                    out[(str(r["case_id"]), str(r["id"]))] = p
                else:
                    ext = Path(r["filename"]).suffix if r["filename"] else None
                    bp = self.blobs.get_blob_path(r["sha256"], ext)
                    if bp and bp.exists():
                        out[(str(r["case_id"]), str(r["id"]))] = bp
        return out

    def find_phash_candidates(self, target_hex: str, exclude_case_id: str) -> list[dict[str, Any]]:
        """Query phash_index using 16-bit multi-index prefix chunks (mi_chunk_0..3)."""
        c0, c1, c2, c3 = _phash_mi_chunks(target_hex)
        if c0 is None:
            return []
        with self._db_lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM phash_index
                WHERE case_id != ?
                  AND (mi_chunk_0 = ? OR mi_chunk_1 = ? OR mi_chunk_2 = ? OR mi_chunk_3 = ?)
                """,
                (exclude_case_id, c0, c1, c2, c3),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                dihedral = [r[f"phash_d{i}"] for i in range(8) if r[f"phash_d{i}"] is not None]
                out.append(
                    {
                        "case_id": r["case_id"],
                        "evidence_id": r["evidence_id"],
                        "origin": r["origin"],
                        "phash": r["phash_d0"],
                        "phash_mirror": r["phash_d4"],
                        "dihedral_hashes": dihedral,
                        "dhash": r["dhash_d0"],
                        "taken_local": r["taken_local"],
                    }
                )
            return out

    def save_override(self, override: dict[str, Any]) -> None:
        with self._db_lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO auditor_overrides (
                    id, case_id, evidence_id, check_id,
                    auditor_name, auditor_id, observed_json, rationale,
                    signature_b64, key_fingerprint, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    override.get("id") or f"ovr_{uuid.uuid4().hex[:8]}",
                    override["case_id"],
                    override["evidence_id"],
                    override["check_id"],
                    override["auditor_name"],
                    override.get("auditor_id"),
                    json.dumps(override["observed"]),
                    override["rationale"],
                    override.get("signature_b64"),
                    override.get("key_fingerprint"),
                    override.get("created_at") or datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()

    def get_overrides(self, case_id: str) -> list[dict[str, Any]]:
        with self._db_lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM auditor_overrides WHERE case_id = ? ORDER BY created_at DESC",
                (case_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["observed"] = json.loads(d.pop("observed_json"))
                out.append(d)
            return out

    def create_case_from_demo(self, demo_key: str) -> str:
        """Create a fresh isolated case from committed demo data."""
        src_dir = self.demo_dir / demo_key
        if not src_dir.exists():
            raise FileNotFoundError(f"Demo directory {demo_key} not found")

        case_id = f"demo_{demo_key}_{uuid.uuid4().hex[:6]}"
        with open(src_dir / "case.json", "r", encoding="utf-8") as f:
            meta = json.load(f)
        meta["id"] = case_id
        meta["demo_key"] = demo_key
        meta["origin"] = "demo"
        meta["created_at"] = datetime.now(timezone.utc).isoformat()
        case_obj = Case.model_validate(meta)
        self.save_case(case_obj)

        files_dir = self.data_dir / "cases" / case_id / "files"
        files_dir.mkdir(parents=True, exist_ok=True)
        evidence_list: list[Evidence] = []

        for p in sorted(src_dir.glob("*.*")):
            if p.name == "case.json":
                continue
            if p.suffix.lower() == ".json":
                shutil.copy2(p, files_dir / p.name)
                continue

            ev_id = p.stem
            is_photo = p.name[0].upper() in ("P", "A", "B", "C", "D")
            kind = "photo" if is_photo else "slip"
            file_bytes = p.read_bytes()
            saved_path = self.save_file(case_id, ev_id, p.suffix.lower(), file_bytes)
            file_sha = ContentAddressedBlobStore.compute_sha256_bytes(file_bytes)

            exif_info = None
            c2pa_info = None
            phash_val, phash_m_val = None, None
            dihedral_vals, dhash_val = None, None
            slip_fields = None
            slip_source = None

            if kind == "photo":
                exif_info = extract_exif(saved_path)
                c2pa_info = extract_c2pa_summary(saved_path)
                dihedral_vals, dhash_val = compute_dihedral_hashes(saved_path)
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
                    kind=kind,  # type: ignore[arg-type]
                    filename=p.name,
                    sha256=file_sha,
                    phash=phash_val,
                    phash_mirror=phash_m_val,
                    dihedral_hashes=dihedral_vals,
                    dhash=dhash_val,
                    exif=exif_info,
                    slip=slip_fields,
                    slip_source=slip_source,  # type: ignore[arg-type]
                    c2pa=c2pa_info,
                )
            )

        self.save_evidence_list(case_id, evidence_list)
        return case_id
