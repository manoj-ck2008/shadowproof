"""Core data models and contracts for SHADOWPROOF."""

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

CheckId = Literal[
    "metadata",
    "editing",
    "sun_scene",
    "weather_scene",
    "duplicate",
    "geo",
    "slip_math",
    "tonnage_match",
    "capacity",
    "energy_balance",
    "continuity",
    "provenance",
]
Status = Literal["pass", "warn", "fail", "info"]
Source = Literal[
    "deterministic",
    "ai_live",
    "ai_cached",
    "heuristic",
    "sidecar",
    "offline_unavailable",
    "ocr_local",
    "human_override",
]

CANON_ORDER: list[CheckId] = [
    "metadata",
    "editing",
    "sun_scene",
    "weather_scene",
    "duplicate",
    "geo",
    "slip_math",
    "tonnage_match",
    "capacity",
    "energy_balance",
    "continuity",
    "provenance",
]

# Legacy v1.1 check order for backward compatibility when running v1.1 8-check profile
LEGACY_CANON_ORDER: list[CheckId] = [
    "metadata",
    "editing",
    "sun_scene",
    "duplicate",
    "geo",
    "slip_math",
    "tonnage_match",
    "capacity",
]

QuestionGroup = Literal["light", "numbers", "images", "places_times", "provenance"]

QUESTION_OF: dict[str, QuestionGroup] = {
    "sun_scene": "light",
    "metadata": "light",
    "editing": "light",
    "weather_scene": "light",
    "duplicate": "images",
    "geo": "places_times",
    "slip_math": "numbers",
    "tonnage_match": "numbers",
    "capacity": "numbers",
    "energy_balance": "numbers",
    "continuity": "numbers",
    "provenance": "provenance",
}


class Case(BaseModel):
    id: str
    name: str
    recycler: str
    plant_lat: float
    plant_lon: float
    capacity_t_per_month: float
    claimed_monthly_t: float
    claimed_bundle_t: float
    period: str
    profile_id: str = "ewaste_cpcb_in"
    plant_polygon_geojson: Optional[dict[str, Any]] = None
    monthly_electricity_kwh: Optional[float] = None
    process_type: Literal[
        "manual_dismantling",
        "mechanical_shredding",
        "pcb_recovery",
        "plastic_extrusion",
        "unspecified",
    ] = "unspecified"
    timezone_iana: Optional[str] = None
    synthetic: bool = True
    origin: Literal["demo", "user"] = "user"
    demo_key: Optional[str] = None
    created_at: datetime


class ExifInfo(BaseModel):
    taken_local: Optional[datetime] = None
    tz_assumed: bool = True
    tz_iana: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    software: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    modified: Optional[datetime] = None


class SlipFields(BaseModel):
    slip_no: Optional[str] = None
    date: Optional[str] = None  # YYYY-MM-DD
    time: Optional[str] = None  # HH:MM if printed
    vehicle_no: Optional[str] = None
    gross_kg: Optional[float] = None
    tare_kg: Optional[float] = None
    net_kg: Optional[float] = None
    material: Optional[str] = None
    legible: bool = True
    confidence: float = 0.0


class Evidence(BaseModel):
    id: str
    case_id: str
    kind: Literal["photo", "slip"]
    role: Optional[Literal["truck_in", "truck_out", "yard", "weighbridge", "gate"]] = None
    filename: str
    sha256: str
    phash: Optional[str] = None
    phash_mirror: Optional[str] = None
    dihedral_hashes: Optional[list[str]] = None
    dhash: Optional[str] = None
    exif: Optional[ExifInfo] = None
    slip: Optional[SlipFields] = None
    slip_source: Optional[Source] = None
    c2pa: Optional[dict[str, Any]] = None


class Step(BaseModel):
    text: str
    kind: Literal["input", "calc", "ai", "assumption", "rule", "result"]
    tag: Optional[str] = None


class CheckResult(BaseModel):
    id: str
    question: QuestionGroup
    scope: Literal["item", "case"]
    evidence_ids: list[str] = Field(default_factory=list)
    status: Status
    title: str
    summary: str
    derivation: list[Step]
    data: dict[str, Any] = Field(default_factory=dict)
    source: Source = "deterministic"
    threshold_note: Optional[str] = None


class SignatureEnvelope(BaseModel):
    algorithm: Literal["Ed25519"] = "Ed25519"
    canon_version: str = "jcs-rfc8785-v1"
    key_fingerprint: str
    signed_at: str
    value_b64: str


class CaseReport(BaseModel):
    case: Case
    evidence: list[Evidence]
    results: list[CheckResult]
    material_inconsistencies: int
    material_checks: list[str]
    warnings: int
    triage_score: int = 0
    band: Literal["LOW", "REVIEW", "HIGH"]
    band_label: str
    ai_status: Literal["live", "cached", "heuristic", "off"]
    thresholds: dict[str, Any]
    generated_at: datetime
    elapsed_ms: int
    report_hash: str
    canon_version: Optional[str] = "jcs-rfc8785-v1"
    signature: Optional[SignatureEnvelope] = None
