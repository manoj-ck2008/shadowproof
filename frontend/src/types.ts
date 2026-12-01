/**
 * Domain types matching backend models exactly.
 */

export type CheckId =
  | 'metadata'
  | 'editing'
  | 'sun_scene'
  | 'duplicate'
  | 'geo'
  | 'slip_math'
  | 'tonnage_match'
  | 'capacity';

export type Status = 'pass' | 'warn' | 'fail' | 'info';

export type Source =
  | 'deterministic'
  | 'ai_live'
  | 'ai_cached'
  | 'heuristic'
  | 'sidecar'
  | 'offline_unavailable';

export interface Case {
  id: str;
  name: str;
  recycler: str;
  plant_lat: number;
  plant_lon: number;
  capacity_t_per_month: number;
  claimed_monthly_t: number;
  claimed_bundle_t: number;
  period: str;
  synthetic: boolean;
  origin: 'demo' | 'user';
  demo_key?: string | null;
  created_at: string;
}

type str = string;

export interface ExifInfo {
  taken_local?: string | null;
  tz_assumed: boolean;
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
  exif?: ExifInfo | null;
  slip?: SlipFields | null;
  slip_source?: Source | null;
}

export interface Step {
  text: string;
  kind: 'input' | 'calc' | 'ai' | 'assumption' | 'rule' | 'result';
  tag?: string | null;
}

export interface CheckResult {
  id: CheckId;
  question: 'light' | 'numbers' | 'images' | 'places_times';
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

export interface CaseReport {
  case: Case;
  evidence: Evidence[];
  results: CheckResult[];
  material_inconsistencies: number;
  material_checks: CheckId[];
  warnings: number;
  band: 'LOW' | 'REVIEW' | 'HIGH';
  band_label: string;
  ai_status: 'live' | 'cached' | 'heuristic' | 'off';
  thresholds: Record<string, any>;
  generated_at: string;
  elapsed_ms: number;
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

export interface AppConfig {
  version: string;
  screening_note: string;
  weights_note: string;
  weights: Record<string, number>;
}

export interface HealthStatus {
  ok: boolean;
  ai: 'ready' | 'offline' | 'no_key';
  model: string;
  fallback_model: string;
  offline_mode: boolean;
  cache_entries: number;
  demo_cache_complete: boolean;
  missing_demo_cache?: string[];
}
