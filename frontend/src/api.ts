import { AppConfig, Case, CaseReport, DemoCaseMeta, Evidence, HealthStatus } from './types';

export async function fetchHealth(): Promise<HealthStatus> {
  const res = await fetch('/api/health');
  if (!res.ok) throw new Error('Health check failed');
  return res.json();
}

export async function fetchConfig(): Promise<AppConfig> {
  const res = await fetch('/api/config');
  if (!res.ok) throw new Error('Config fetch failed');
  return res.json();
}

export async function fetchDemoCases(): Promise<DemoCaseMeta[]> {
  const res = await fetch('/api/demo/cases');
  if (!res.ok) throw new Error('Failed to load demo cases');
  return res.json();
}

export async function loadDemoCase(key: string): Promise<string> {
  const res = await fetch(`/api/demo/load/${key}`, { method: 'POST' });
  if (!res.ok) throw new Error(`Failed to instantiate demo case ${key}`);
  const data = await res.json();
  return data.case_id;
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
}): Promise<Case> {
  const res = await fetch('/api/cases', {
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

  const res = await fetch(`/api/cases/${caseId}/evidence`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error('Failed to upload evidence');
  return res.json();
}

export async function fetchCaseReport(caseId: string): Promise<CaseReport> {
  const res = await fetch(`/api/cases/${caseId}/report`);
  if (!res.ok) throw new Error('Failed to fetch case report');
  return res.json();
}

export function getThumbnailUrl(caseId: string, evidenceId: string): string {
  return `/api/cases/${caseId}/thumb/${evidenceId}`;
}
