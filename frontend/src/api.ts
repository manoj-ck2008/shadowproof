import {
  AppConfig,
  CaliperResult,
  Case,
  CaseListItem,
  CaseReport,
  DemoCaseMeta,
  Evidence,
  HealthStatus,
} from './types';

export function getAuthHeaders(): Record<string, string> {
  try {
    const token = localStorage.getItem('shadowproof_api_key')?.trim();
    if (token) return { Authorization: `Bearer ${token}` };
  } catch {
    // Ignore storage access errors in private/restricted browsers
  }
  return {};
}

export class AuthRequiredError extends Error {
  constructor(message = 'Authentication required') {
    super(message);
    this.name = 'AuthRequiredError';
  }
}

let onAuthRequired: (() => void) | null = null;
export function setAuthRequiredHandler(fn: (() => void) | null) {
  onAuthRequired = fn;
}

export async function apiFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const auth = getAuthHeaders();
  if (auth.Authorization && !headers.has('Authorization')) {
    headers.set('Authorization', auth.Authorization);
  }
  const resp = await fetch(url, { credentials: 'same-origin', ...init, headers });
  if (resp.status === 401 && url !== '/api/auth/session') {
    onAuthRequired?.();
    throw new AuthRequiredError('API key required to access this server.');
  }
  return resp;
}

export async function createAuthSession(apiKey: string): Promise<boolean> {
  const resp = await fetch('/api/auth/session', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ api_key: apiKey }),
  });
  return resp.ok;
}

export async function clearAuthSession(): Promise<void> {
  await fetch('/api/auth/session', { method: 'DELETE', credentials: 'same-origin' }).catch(() => undefined);
}

export async function fetchHealth(): Promise<HealthStatus> {
  const res = await apiFetch('/api/health');
  if (!res.ok) throw new Error('Health check failed');
  return res.json();
}

export async function fetchConfig(): Promise<AppConfig> {
  const res = await apiFetch('/api/config');
  if (!res.ok) throw new Error('Config fetch failed');
  return res.json();
}

export async function fetchDemoCases(includeFixtures: boolean = false): Promise<DemoCaseMeta[]> {
  const qs = includeFixtures ? '?include_fixtures=true' : '';
  const res = await apiFetch(`/api/demo/cases${qs}`);
  if (!res.ok) throw new Error('Failed to load demo cases');
  return res.json();
}

export async function loadDemoCase(key: string): Promise<string> {
  const res = await apiFetch(`/api/demo/load/${key}`, { method: 'POST' });
  if (!res.ok) throw new Error(`Failed to instantiate demo case ${key}`);
  const data = await res.json();
  return data.case_id;
}

export async function fetchCasesList(): Promise<CaseListItem[]> {
  const res = await apiFetch('/api/cases');
  if (!res.ok) throw new Error('Failed to list evaluated cases');
  return res.json();
}

export async function createCase(payload: {
  name: string;
  recycler: string;
  plant_lat: number;
  plant_lon: number;
  capacity_t_per_month: number;
  claimed_monthly_t: number;
  claimed_bundle_t: number;
  period: string;
  profile_id?: string;
  monthly_electricity_kwh?: number | null;
  process_type?: string;
}): Promise<Case> {
  const res = await apiFetch('/api/cases', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to create case');
  return res.json();
}

export async function uploadEvidence(
  caseId: string,
  files: File[],
  kinds: string[],
  roles?: string[]
): Promise<Evidence[]> {
  const formData = new FormData();
  files.forEach((f) => formData.append('files', f));
  kinds.forEach((k) => formData.append('kinds', k));
  if (roles) {
    roles.forEach((r) => formData.append('roles', r));
  }

  const res = await apiFetch(`/api/cases/${caseId}/evidence`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error('Failed to upload evidence');
  return res.json();
}

export async function importCaseZip(
  file: File,
  profileId: string = 'ewaste_cpcb_in'
): Promise<{ case_id: string; evidence_count: number }> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('profile_id', profileId);
  const res = await apiFetch('/api/cases/import-zip', {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to import evidence bundle');
  }
  return res.json();
}

export async function fetchCaseReport(caseId: string): Promise<CaseReport> {
  const res = await apiFetch(`/api/cases/${caseId}/report`);
  if (!res.ok) throw new Error('Failed to fetch case report');
  return res.json();
}

export async function submitAuditorOverride(
  caseId: string,
  evidenceId: string,
  payload: {
    check_id: string;
    auditor_name: string;
    auditor_id?: string;
    observed: Record<string, any>;
    rationale: string;
  }
): Promise<CaseReport> {
  const res = await apiFetch(`/api/cases/${caseId}/evidence/${evidenceId}/override`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to submit auditor override');
  }
  return res.json();
}

export async function evaluateShadowCaliper(payload: {
  base_xy: [number, number];
  top_xy: [number, number];
  tip_xy: [number, number];
  sun_curve: number[][];
  uncertainty_deg?: number;
  claimed_elev_deg?: number | null;
}): Promise<CaliperResult> {
  const res = await apiFetch('/api/tools/shadow-caliper', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to evaluate shadow caliper geometry');
  return res.json();
}

export function getThumbnailUrl(caseId: string, evidenceId: string): string {
  return `/api/cases/${caseId}/thumb/${evidenceId}`;
}

export function getEvidenceFileUrl(caseId: string, evidenceId: string): string {
  return `/api/cases/${caseId}/evidence/${evidenceId}/file`;
}

export function getEvidenceElaUrl(caseId: string, evidenceId: string): string {
  return `/api/cases/${caseId}/evidence/${evidenceId}/ela`;
}

export function getDemoPoolImageUrl(evidenceId: string): string {
  return `/api/demo/pool/${encodeURIComponent(evidenceId)}`;
}

export function getPdfDownloadUrl(caseId: string): string {
  return `/api/cases/${caseId}/report.pdf`;
}

export function getBundleDownloadUrl(caseId: string): string {
  return `/api/cases/${caseId}/report.spbundle.zip`;
}
