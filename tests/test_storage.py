"""Tests for SQLite WAL repository, content-addressed blobs, and concurrent writes."""

import asyncio
from datetime import datetime, timezone
import io
from PIL import Image

from shadowproof.core.models import Case, Evidence
from shadowproof.core.pipeline import analyze_case
from shadowproof.observers.gemini import GeminiObserver
from shadowproof.storage import ContentAddressedBlobStore, SQLiteCaseRepository


def test_blob_store_dedup_and_thumbs(tmp_path):
    blobs = ContentAddressedBlobStore(tmp_path)
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), color=(40, 120, 200)).save(buf, format="JPEG")
    raw = buf.getvalue()

    sha1, path1 = blobs.put_blob(raw, ".jpg")
    sha2, path2 = blobs.put_blob(raw, "jpg")
    assert sha1 == sha2
    assert path1 == path2
    assert path1.exists()

    thumb = blobs.put_thumbnail(sha1, raw)
    assert thumb is not None and thumb.exists()


def test_sqlite_wal_demo_isolation_and_concurrency(tmp_path):
    repo = SQLiteCaseRepository(data_dir=tmp_path)
    pool_before = len(repo.get_pool())
    assert pool_before >= 1

    # Demo case A must NOT write to phash_index
    demo_ids = [repo.create_case_from_demo("caseA") for _ in range(10)]
    observer = GeminiObserver(offline_mode=True)

    async def _run_all():
        return await asyncio.gather(*(analyze_case(cid, repo, observer) for cid in demo_ids))

    reports = asyncio.run(_run_all())
    assert len(reports) == 10
    assert all(r.material_inconsistencies == 4 for r in reports)
    assert len(repo.get_pool()) == pool_before


def test_sqlite_user_case_appends_pool_and_slips(tmp_path):
    repo = SQLiteCaseRepository(data_dir=tmp_path)
    case = Case(
        id="user_001",
        name="User Case",
        recycler="Test Plant",
        plant_lat=13.0,
        plant_lon=77.5,
        capacity_t_per_month=100.0,
        claimed_monthly_t=50.0,
        claimed_bundle_t=5.0,
        period="2026-09",
        origin="user",
        created_at=datetime.now(timezone.utc),
    )
    repo.save_case(case)
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), color=(10, 200, 50)).save(buf, format="JPEG")
    saved = repo.save_file("user_001", "P1", ".jpg", buf.getvalue())
    assert saved.exists()

    repo.save_evidence_list(
        "user_001",
        [
            Evidence(
                id="P1",
                case_id="user_001",
                kind="photo",
                filename="P1.jpg",
                sha256="abc123",
                phash="0f0f0f0f0f0f0f0f",
                phash_mirror="f0f0f0f0f0f0f0f0",
            )
        ],
    )
    loaded_ev = repo.get_evidence_list("user_001")
    assert len(loaded_ev) == 1
    assert loaded_ev[0].phash == "0f0f0f0f0f0f0f0f"

    repo.register_slips(
        "user_001",
        "user",
        [{"evidence_id": "S1", "slip_no_norm": "SLIP999", "vehicle_no_norm": "KA01AB1234"}],
    )
    conflicts = repo.find_slip_conflicts("SLIP999", exclude_case_id="user_002")
    assert len(conflicts) == 1
    assert conflicts[0]["case_id"] == "user_001"
