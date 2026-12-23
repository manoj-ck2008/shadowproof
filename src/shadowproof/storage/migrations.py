"""SQLite WAL schema and idempotent migrations matching Graph 4 ERD."""

import sqlite3

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    recycler TEXT NOT NULL,
    profile_id TEXT NOT NULL DEFAULT 'ewaste_cpcb_in',
    plant_lat REAL NOT NULL,
    plant_lon REAL NOT NULL,
    plant_polygon_geojson TEXT,
    capacity_t_per_month REAL NOT NULL,
    claimed_monthly_t REAL NOT NULL,
    claimed_bundle_t REAL NOT NULL,
    monthly_electricity_kwh REAL,
    process_type TEXT NOT NULL DEFAULT 'unspecified',
    period TEXT NOT NULL,
    timezone_iana TEXT,
    synthetic INTEGER NOT NULL DEFAULT 1,
    origin TEXT NOT NULL DEFAULT 'user',
    demo_key TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence (
    id TEXT NOT NULL,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    role TEXT,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    blob_path TEXT,
    thumb_path TEXT,
    exif_json TEXT,
    slip_json TEXT,
    slip_source TEXT,
    c2pa_json TEXT,
    phash TEXT,
    phash_mirror TEXT,
    dihedral_hashes_json TEXT,
    dhash TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (case_id, id)
);

CREATE TABLE IF NOT EXISTS phash_index (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    origin TEXT NOT NULL,
    phash_d0 TEXT NOT NULL,
    phash_d1 TEXT,
    phash_d2 TEXT,
    phash_d3 TEXT,
    phash_d4 TEXT,
    phash_d5 TEXT,
    phash_d6 TEXT,
    phash_d7 TEXT,
    dhash_d0 TEXT,
    mi_chunk_0 INTEGER,
    mi_chunk_1 INTEGER,
    mi_chunk_2 INTEGER,
    mi_chunk_3 INTEGER,
    taken_local TEXT
);

CREATE INDEX IF NOT EXISTS idx_phash_case ON phash_index(case_id);
CREATE INDEX IF NOT EXISTS idx_phash_mi0 ON phash_index(mi_chunk_0);
CREATE INDEX IF NOT EXISTS idx_phash_mi1 ON phash_index(mi_chunk_1);
CREATE INDEX IF NOT EXISTS idx_phash_mi2 ON phash_index(mi_chunk_2);
CREATE INDEX IF NOT EXISTS idx_phash_mi3 ON phash_index(mi_chunk_3);

CREATE TABLE IF NOT EXISTS slip_registry (
    row_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    slip_no_norm TEXT NOT NULL,
    vehicle_no_norm TEXT,
    slip_date TEXT,
    gross_kg REAL,
    tare_kg REAL,
    net_kg REAL,
    origin TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_slip_serial ON slip_registry(slip_no_norm);
CREATE INDEX IF NOT EXISTS idx_slip_case ON slip_registry(case_id);

CREATE TABLE IF NOT EXISTS reports (
    report_hash TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    canon_version TEXT,
    band TEXT NOT NULL,
    material_inconsistencies INTEGER NOT NULL,
    warnings INTEGER NOT NULL,
    triage_score INTEGER NOT NULL DEFAULT 0,
    ed25519_sig TEXT,
    key_fingerprint TEXT,
    report_json TEXT NOT NULL,
    generated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reports_case ON reports(case_id, generated_at DESC);

CREATE TABLE IF NOT EXISTS auditor_overrides (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    evidence_id TEXT NOT NULL,
    check_id TEXT NOT NULL,
    auditor_name TEXT NOT NULL,
    auditor_id TEXT,
    observed_json TEXT NOT NULL,
    rationale TEXT NOT NULL,
    signature_b64 TEXT,
    key_fingerprint TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_overrides_case ON auditor_overrides(case_id);
"""


def apply_migrations(conn: sqlite3.Connection) -> None:
    """Apply WAL pragmas and idempotent schema creation + additive column migrations."""
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.executescript(SCHEMA_SQL)

    # Idempotent additive migration for existing SQLite databases missing override signature columns
    existing_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(auditor_overrides)").fetchall()
    }
    if "signature_b64" not in existing_cols:
        conn.execute("ALTER TABLE auditor_overrides ADD COLUMN signature_b64 TEXT;")
    if "key_fingerprint" not in existing_cols:
        conn.execute("ALTER TABLE auditor_overrides ADD COLUMN key_fingerprint TEXT;")
    conn.commit()
