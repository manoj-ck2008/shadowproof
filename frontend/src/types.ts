/**
 * Domain types matching SHADOWPROOF v2.0 backend models.
 */

export type CheckId =
  | 'metadata'
  | 'editing'
  | 'sun_scene'
  | 'weather_scene'
  | 'duplicate'
  | 'geo'
  | 'slip_math'
  | 'tonnage_match'
  | 'capacity'
  | 'energy_balance'
  | 'continuity'
  | 'provenance';

export type QuestionGroup =
  | 'light'
  | 'numbers'
  | 'images'
  | 'places_times'
  | 'provenance';

export type Status = 'pass' | 'warn' | 'fail' | 'info';

export type Source =
  | 'deterministic'
  | 'ai_live'
  | 'ai_cached'
  | 'heuristic'
  | 'sidecar'
  | 'offline_unavailable'
  | 'ocr_local'
  | 'human_override';

export interface Case {
  id: string;
  name: string;
  recycler: string;
  plant_lat: number;
  plant_lon: number;
  capacity_t_per_month: number;
  claimed_monthly_t: number;
  claimed_bundle_t: number;
  period: string;
  profile_id?: string;
  plant_polygon_geojson?: Record<string, any> | null;
  monthly_electricity_kwh?: number | null;
  process_type?:
    | 'manual_dismantling'
    | 'mechanical_shredding'
    | 'pcb_recovery'
    | 'plastic_extrusion'
    | 'unspecified';
  timezone_iana?: string | null;
  synthetic: boolean;
  origin: 'demo' | 'user';
  demo_key?: string | null;
  created_at: string;
}

export interface ExifInfo {
  taken_local?: string | null;
  tz_assumed: boolean;
  tz_iana?: string | null;
  lat?: number | null;
  lon?: number | null;
  software?: string | null;
  make?: string | null;
  model?: string | null;
  modified?: string | null;
}

export interface SlipFields {
  slip_no?: string | null;
  date?: string | null;
  time?: string | null;
  vehicle_no?: string | null;
  gross_kg?: number | null;
  tare_kg?: number | null;
  net_kg?: number | null;
  material?: string | null;
  legible: boolean;
  confidence: number;
}

export interface Evidence {
  id: string;
  case_id: string;
  kind: 'photo' | 'slip';
  role?: 'truck_in' | 'truck_out' | 'yard' | 'weighbridge' | 'gate' | null;
  filename: string;
  sha256: string;
  phash?: string | null;
  phash_mirror?: string | null;
  dihedral_hashes?: string[] | null;
  dhash?: string | null;
  exif?: ExifInfo | null;
  slip?: SlipFields | null;
  slip_source?: Source | null;
  c2pa?: Record<string, any> | null;
}

export interface Step {
  text: string;
  kind: 'input' | 'calc' | 'ai' | 'assumption' | 'rule' | 'result';
  tag?: string | null;
}

export interface CheckResult {
  id: string;
  question: QuestionGroup;
  scope: 'item' | 'case';
  evidence_ids: string[];
  status: Status;
  title: string;
  summary: string;
  derivation: Step[];
  data: Record<string, any>;
  source: Source;
  threshold_note?: string | null;
}

export interface SignatureEnvelope {
  algorithm: string;
  canon_version: string;
  key_fingerprint: string;
  signed_at: string;
  value_b64: string;
}

export interface CaseReport {
  case: Case;
  evidence: Evidence[];
  results: CheckResult[];
  material_inconsistencies: number;
  material_checks: string[];
  warnings: number;
  triage_score?: number;
  band: 'LOW' | 'REVIEW' | 'HIGH';
  band_label: string;
  ai_status: 'live' | 'cached' | 'heuristic' | 'off';
  thresholds: Record<string, any>;
  generated_at: string;
  elapsed_ms: number;
  report_hash: string;
  canon_version?: string | null;
  signature?: SignatureEnvelope | null;
}

export interface CaseListItem {
  case: Case;
  band: 'LOW' | 'REVIEW' | 'HIGH';
  band_label: string;
  material_inconsistencies: number;
  warnings: number;
  triage_score?: number;
  report_hash: string;
}

export interface DemoCaseMeta {
  key: string;
  name: string;
  blurb: string;
  recycler?: string;
  period?: string;
  declared_bundle_t?: number;
  photo_count?: number;
  slip_count?: number;
  plant_lat?: number;
  plant_lon?: number;
}

export interface ProfileSummary {
  profile_id: string;
  display_name: string;
  jurisdiction: string;
  default_timezone: string;
  weather_enabled: boolean;
  enabled_checks: string[];
}

export interface AppConfig {
  version: string;
  screening_note: string;
  weights_note: string;
  weights: Record<string, number>;
  profiles?: ProfileSummary[];
}

export interface HealthStatus {
  ok: boolean;
  ai: 'ready' | 'offline' | 'no_key';
  provider?: string;
  model: string;
  fallback_model: string;
  offline_mode: boolean;
  cache_entries: number;
  demo_cache_complete: boolean;
  missing_demo_cache?: string[];
}

export interface CompatibleWindow {
  start_minute: number;
  end_minute: number;
  start_hhmm: string;
  end_hhmm: string;
}

export interface CaliperResult {
  valid: boolean;
  status: string;
  object_px?: number;
  shadow_px?: number;
  ratio_l_over_h?: number;
  elev_raw_deg: number | null;
  uncertainty_deg?: number;
  elev_band_deg: [number, number] | null;
  compatible_windows: CompatibleWindow[];
  reason?: string;
  note: string;
}
