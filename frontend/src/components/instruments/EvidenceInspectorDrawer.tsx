import React, { useEffect, useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import * as Tabs from '@radix-ui/react-tabs';
import { Check, Copy, FileCheck, Loader2, ShieldAlert, X } from 'lucide-react';
import {
  getEvidenceElaUrl,
  getEvidenceFileUrl,
  submitAuditorOverride,
} from '../../api';
import { InspectorTab, useAppStore } from '../../store';
import { parseEvidenceWallClock, parseSlipWallClock } from '../../utils/time';

export const EvidenceInspectorDrawer: React.FC = () => {
  const {
    activeCaseId,
    evidence,
    results,
    inspectedEvidenceId,
    inspectorTab,
    closeInspector,
    setInspectorTab,
    applyReportUpdate,
  } = useAppStore();

  const item = evidence.find((e) => e.id === inspectedEvidenceId) || null;

  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [auditorName, setAuditorName] = useState('Lead Field Auditor');
  const [auditorId, setAuditorId] = useState('AUD-001');
  const [overrideCheck, setOverrideCheck] = useState<'sun_scene' | 'slip_math'>('sun_scene');
  const [overrideTod, setOverrideTod] = useState('daylight');
  const [overrideSky, setOverrideSky] = useState(true);
  const [overrideShadows, setOverrideShadows] = useState(false);
  const [overrideArtificial, setOverrideArtificial] = useState(false);
  const [slipGross, setSlipGross] = useState('');
  const [slipTare, setSlipTare] = useState('');
  const [slipNet, setSlipNet] = useState('');
  const [slipDate, setSlipDate] = useState('');
  const [slipTime, setSlipTime] = useState('');
  const [slipVehicle, setSlipVehicle] = useState('');
  const [overrideRationale, setOverrideRationale] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [overrideError, setOverrideError] = useState<string | null>(null);
  const [overrideSuccess, setOverrideSuccess] = useState<string | null>(null);
  const [elaLoaded, setElaLoaded] = useState(false);

  useEffect(() => {
    if (!item) return;
    setOverrideCheck(item.kind === 'slip' ? 'slip_math' : 'sun_scene');
    setOverrideTod('daylight');
    setOverrideSky(true);
    setOverrideShadows(false);
    setOverrideArtificial(false);
    setOverrideRationale('');
    setSlipGross(item.slip?.gross_kg != null ? String(item.slip.gross_kg) : '');
    setSlipTare(item.slip?.tare_kg != null ? String(item.slip.tare_kg) : '');
    setSlipNet(item.slip?.net_kg != null ? String(item.slip.net_kg) : '');
    setSlipDate(item.slip?.date || '');
    setSlipTime(item.slip?.time || '');
    setSlipVehicle(item.slip?.vehicle_no || '');
    setOverrideError(null);
    setOverrideSuccess(null);
    setElaLoaded(false);
  }, [item?.id]);

  if (!activeCaseId || !item) return null;

  const itemResults = results.filter((r) => r.evidence_ids.includes(item.id));
  const wallClock =
    item.kind === 'photo'
      ? parseEvidenceWallClock(item.exif?.taken_local)
      : parseSlipWallClock(item.slip?.date, item.slip?.time);

  const copyText = (label: string, val: string) => {
    void navigator.clipboard?.writeText(val);
    setCopiedKey(label);
    setTimeout(() => setCopiedKey(null), 1500);
  };

  const handleOverrideSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!overrideRationale.trim()) {
      setOverrideError('Rationale note is required for audit trail.');
      return;
    }
    setSubmitting(true);
    setOverrideError(null);
    setOverrideSuccess(null);
    try {
      const numOrNull = (v: string) => (v.trim() === '' ? null : Number(v));
      const observed =
        overrideCheck === 'sun_scene'
          ? {
              time_of_day: overrideTod,
              sky_visible: overrideSky,
              hard_shadows_visible: overrideShadows,
              artificial_lighting: overrideArtificial,
              confidence: 1.0,
            }
          : {
              legible: true,
              slip_no: item.slip?.slip_no ?? null,
              date: slipDate.trim() || null,
              time: slipTime.trim() || null,
              vehicle_no: slipVehicle.trim() || null,
              gross_kg: numOrNull(slipGross),
              tare_kg: numOrNull(slipTare),
              net_kg: numOrNull(slipNet),
              material: item.slip?.material ?? null,
              confidence: 1.0,
            };
      const updated = await submitAuditorOverride(activeCaseId, item.id, {
        check_id: overrideCheck,
        auditor_name: auditorName,
        auditor_id: auditorId || undefined,
        observed,
        rationale: overrideRationale,
      });
      applyReportUpdate(updated);
      setOverrideSuccess('Override signed with operator Ed25519 key and report digest refreshed.');
      setOverrideRationale('');
    } catch (err: any) {
      setOverrideError(err?.message || 'Override request failed');
    } finally {
      setSubmitting(false);
    }
  };

  const tabBtnStyle = (tab: InspectorTab) => ({
    padding: '6px 10px',
    fontSize: '12px',
    fontWeight: 600,
    borderBottom: inspectorTab === tab ? '2px solid var(--accent)' : '2px solid transparent',
    color: inspectorTab === tab ? 'var(--accent)' : 'var(--text-muted)',
  });

  return (
    <Dialog.Root open={Boolean(inspectedEvidenceId)} onOpenChange={(o) => !o && closeInspector()}>
      <Dialog.Portal>
        <Dialog.Overlay
          className="fixed inset-0 z-40"
          style={{ backgroundColor: 'rgba(3, 7, 18, 0.65)' }}
        />
        <Dialog.Content
          className="fixed inset-y-0 right-0 z-50 flex w-full max-w-2xl flex-col border-l shadow-2xl"
          style={{
            backgroundColor: 'var(--bg-card)',
            borderColor: 'var(--border-strong)',
            color: 'var(--text-primary)',
          }}
        >
          <div
            className="flex items-center justify-between border-b px-5 py-4"
            style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-header)' }}
          >
            <div>
              <Dialog.Title className="flex items-center gap-2 text-base font-bold">
                <span className="font-mono">{item.id}</span>
                <span className="badge badge-info">{item.kind}</span>
                {item.role && <span className="badge badge-source">{item.role}</span>}
              </Dialog.Title>
              <Dialog.Description className="text-xs font-mono" style={{ color: 'var(--text-muted)' }}>
                {item.filename}
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close evidence inspector"
                className="rounded p-1.5 hover:opacity-75"
                style={{ color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </Dialog.Close>
          </div>

          <Tabs.Root
            value={inspectorTab}
            onValueChange={(v) => setInspectorTab(v as InspectorTab)}
            className="flex min-h-0 flex-1 flex-col"
          >
            <Tabs.List
              className="flex flex-wrap gap-1 border-b px-4 pt-2"
              style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-header)' }}
            >
              <Tabs.Trigger value="summary" style={tabBtnStyle('summary')}>Summary</Tabs.Trigger>
              <Tabs.Trigger value="exif" style={tabBtnStyle('exif')}>EXIF / XMP</Tabs.Trigger>
              <Tabs.Trigger value="c2pa" style={tabBtnStyle('c2pa')}>C2PA Chain</Tabs.Trigger>
              <Tabs.Trigger value="ela" style={tabBtnStyle('ela')}>ELA Lens</Tabs.Trigger>
              <Tabs.Trigger value="override" style={tabBtnStyle('override')}>Override</Tabs.Trigger>
              <Tabs.Trigger value="hashes" style={tabBtnStyle('hashes')}>Hashes</Tabs.Trigger>
            </Tabs.List>

            <div className="flex-1 overflow-y-auto p-5 text-xs">
              <Tabs.Content value="summary" className="space-y-4">
                <div className="overflow-hidden rounded-lg border" style={{ borderColor: 'var(--border-subtle)' }}>
                  <img
                    src={getEvidenceFileUrl(activeCaseId, item.id)}
                    alt={`Full preview of ${item.filename}`}
                    className="max-h-72 w-full object-contain"
                    style={{ backgroundColor: 'var(--bg-inset)' }}
                  />
                </div>

                <div className="grid grid-cols-2 gap-3 rounded-lg border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}>
                  <div>
                    <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Capture Wall Clock</div>
                    <div className="font-mono font-semibold">
                      {wallClock ? `${wallClock.dateYMD} ${wallClock.displayFull}` : 'Not recorded'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>GPS Coordinates</div>
                    <div className="font-mono font-semibold">
                      {item.exif?.lat != null && item.exif?.lon != null
                        ? `${item.exif.lat.toFixed(5)}, ${item.exif.lon.toFixed(5)}`
                        : 'Missing'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Camera / Device</div>
                    <div>
                      {[item.exif?.make, item.exif?.model].filter(Boolean).join(' ') || 'Not specified'}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Linked Checks</div>
                    <div className="font-mono">
                      {itemResults.length} {itemResults.length === 1 ? 'evaluation' : 'evaluations'}
                    </div>
                  </div>
                </div>

                {itemResults.map((r, idx) => (
                  <div
                    key={`${r.id}-${idx}`}
                    className="rounded border p-2.5"
                    style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{r.title}</span>
                      <span className={`badge badge-${r.status}`}>{r.status}</span>
                    </div>
                    <p className="mt-1" style={{ color: 'var(--text-muted)' }}>{r.summary}</p>
                  </div>
                ))}
              </Tabs.Content>

              <Tabs.Content value="exif" className="space-y-3">
                <h4 className="font-semibold">Normalized EXIF / XMP Telemetry</h4>
                <div className="grid grid-cols-1 gap-2 rounded-lg border p-3 font-mono sm:grid-cols-2" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}>
                  <div>taken_local: {item.exif?.taken_local || '--'}</div>
                  <div>tz_assumed: {String(item.exif?.tz_assumed ?? true)}</div>
                  <div>tz_iana: {item.exif?.tz_iana || '--'}</div>
                  <div>software: {item.exif?.software || 'None'}</div>
                  <div>make: {item.exif?.make || '--'}</div>
                  <div>model: {item.exif?.model || '--'}</div>
                  <div>lat: {item.exif?.lat ?? '--'}</div>
                  <div>lon: {item.exif?.lon ?? '--'}</div>
                </div>
                {item.slip && (
                  <>
                    <h4 className="font-semibold">Extracted Weighbridge Slip Fields ({item.slip_source || 'cache'})</h4>
                    <div className="grid grid-cols-2 gap-2 rounded-lg border p-3 font-mono" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}>
                      <div>slip_no: {item.slip.slip_no || '--'}</div>
                      <div>date/time: {item.slip.date || '--'} {item.slip.time || ''}</div>
                      <div>gross_kg: {item.slip.gross_kg ?? '--'}</div>
                      <div>tare_kg: {item.slip.tare_kg ?? '--'}</div>
                      <div>net_kg: {item.slip.net_kg ?? '--'}</div>
                      <div>vehicle: {item.slip.vehicle_no || '--'}</div>
                    </div>
                  </>
                )}
              </Tabs.Content>

              <Tabs.Content value="c2pa" className="space-y-3">
                <div className="flex items-center gap-2 font-semibold">
                  <FileCheck size={16} style={{ color: 'var(--accent)' }} />
                  C2PA Content Credentials Inspection
                </div>
                {item.c2pa && item.c2pa.present ? (
                  <pre
                    className="overflow-x-auto rounded-lg border p-3 font-mono text-[11px]"
                    style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}
                  >
                    {JSON.stringify(item.c2pa, null, 2)}
                  </pre>
                ) : (
                  <div
                    className="rounded-lg border p-4"
                    style={{ borderColor: 'var(--status-info-border)', backgroundColor: 'var(--status-info-bg)' }}
                  >
                    <div className="font-semibold">No C2PA Content Credentials manifest present</div>
                    <p className="mt-1" style={{ color: 'var(--text-muted)' }}>
                      Most legacy field smartphones do not embed C2PA manifests. Absence emits an informational screening note rather than a penalty.
                    </p>
                  </div>
                )}
              </Tabs.Content>

              <Tabs.Content value="ela" className="space-y-3">
                <div
                  className="flex items-start gap-2 rounded-lg border p-3"
                  style={{ borderColor: 'var(--status-info-border)', backgroundColor: 'var(--status-info-bg)' }}
                >
                  <ShieldAlert size={16} style={{ color: 'var(--accent)', flexShrink: 0 }} />
                  <div>
                    <div className="font-semibold">Informational Error Level Analysis (ELA) Lens</div>
                    <p className="mt-0.5" style={{ color: 'var(--text-muted)' }}>
                      Highlights JPEG re-compression residual gradients (Q=90 diff x18). Informational visualization only; never an automated failure signal because legitimate camera crops, messaging apps, and filters alter quantization tables.
                    </p>
                  </div>
                </div>
                <div
                  className="relative overflow-hidden rounded-lg border p-2"
                  style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}
                >
                  {!elaLoaded && (
                    <div className="flex h-64 w-full items-center justify-center gap-2 text-xs" style={{ color: 'var(--text-muted)' }}>
                      <Loader2 size={15} className="animate-spin" style={{ color: 'var(--accent)' }} />
                      Computing Error Level Analysis heatmap…
                    </div>
                  )}
                  <img
                    src={getEvidenceElaUrl(activeCaseId, item.id)}
                    alt={`Error Level Analysis heatmap for ${item.id}`}
                    onLoad={() => setElaLoaded(true)}
                    onError={() => setElaLoaded(true)}
                    className={`max-h-80 w-full rounded object-contain transition-opacity ${elaLoaded ? 'opacity-100' : 'hidden opacity-0'}`}
                  />
                </div>
              </Tabs.Content>

              <Tabs.Content value="override" className="space-y-4">
                <p style={{ color: 'var(--text-muted)' }}>
                  Human auditor overrides update the observed sensor reading (never the deterministic equations) and recompute + re-sign the case report with an auditable trail.
                </p>
                <form onSubmit={handleOverrideSubmit} className="space-y-3">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <label className="block">
                      <span className="mb-1 block font-semibold">Auditor Name</span>
                      <input
                        type="text"
                        value={auditorName}
                        onChange={(e) => setAuditorName(e.target.value)}
                        className="w-full rounded border px-2.5 py-1.5"
                        style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        required
                      />
                    </label>
                    <label className="block">
                      <span className="mb-1 block font-semibold">Auditor ID</span>
                      <input
                        type="text"
                        value={auditorId}
                        onChange={(e) => setAuditorId(e.target.value)}
                        className="w-full rounded border px-2.5 py-1.5 font-mono"
                        style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                      />
                    </label>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <label className="block">
                      <span className="mb-1 block font-semibold">Target Check</span>
                      <select
                        value={overrideCheck}
                        onChange={(e) => setOverrideCheck(e.target.value as 'sun_scene' | 'slip_math')}
                        className="w-full rounded border px-2.5 py-1.5"
                        style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                      >
                        <option value="sun_scene">sun_scene (Scene Illumination)</option>
                        <option value="slip_math">slip_math (Slip Legibility)</option>
                      </select>
                    </label>

                    {overrideCheck === 'sun_scene' ? (
                      <label className="block">
                        <span className="mb-1 block font-semibold">Observed Scene Lighting</span>
                        <select
                          value={overrideTod}
                          onChange={(e) => setOverrideTod(e.target.value)}
                          className="w-full rounded border px-2.5 py-1.5"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        >
                          <option value="daylight">daylight</option>
                          <option value="twilight">twilight</option>
                          <option value="night">night / artificial lighting</option>
                          <option value="unclear">unclear / indoor obscured</option>
                        </select>
                      </label>
                    ) : (
                      <label className="block">
                        <span className="mb-1 block font-semibold">Vehicle Plate (optional)</span>
                        <input
                          type="text"
                          value={slipVehicle}
                          onChange={(e) => setSlipVehicle(e.target.value)}
                          placeholder="KA-01-EA-4912"
                          className="w-full rounded border px-2.5 py-1.5 font-mono"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        />
                      </label>
                    )}
                  </div>

                  {overrideCheck === 'sun_scene' ? (
                    <div className="flex flex-wrap gap-4 rounded border p-2.5" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}>
                      <label className="flex items-center gap-1.5">
                        <input type="checkbox" checked={overrideSky} onChange={(e) => setOverrideSky(e.target.checked)} />
                        <span>Sky visible</span>
                      </label>
                      <label className="flex items-center gap-1.5">
                        <input type="checkbox" checked={overrideShadows} onChange={(e) => setOverrideShadows(e.target.checked)} />
                        <span>Hard cast shadows</span>
                      </label>
                      <label className="flex items-center gap-1.5">
                        <input type="checkbox" checked={overrideArtificial} onChange={(e) => setOverrideArtificial(e.target.checked)} />
                        <span>Artificial lighting</span>
                      </label>
                    </div>
                  ) : (
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                      <label className="block">
                        <span className="mb-1 block font-semibold">Gross (kg)</span>
                        <input
                          type="number"
                          step="1"
                          value={slipGross}
                          onChange={(e) => setSlipGross(e.target.value)}
                          className="w-full rounded border px-2 py-1 font-mono"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block font-semibold">Tare (kg)</span>
                        <input
                          type="number"
                          step="1"
                          value={slipTare}
                          onChange={(e) => setSlipTare(e.target.value)}
                          className="w-full rounded border px-2 py-1 font-mono"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block font-semibold">Net (kg)</span>
                        <input
                          type="number"
                          step="1"
                          value={slipNet}
                          onChange={(e) => setSlipNet(e.target.value)}
                          className="w-full rounded border px-2 py-1 font-mono"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block font-semibold">Date (YYYY-MM-DD)</span>
                        <input
                          type="text"
                          value={slipDate}
                          onChange={(e) => setSlipDate(e.target.value)}
                          placeholder="2026-09-12"
                          className="w-full rounded border px-2 py-1 font-mono"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        />
                      </label>
                      <label className="block">
                        <span className="mb-1 block font-semibold">Time (HH:MM)</span>
                        <input
                          type="text"
                          value={slipTime}
                          onChange={(e) => setSlipTime(e.target.value)}
                          placeholder="14:30"
                          className="w-full rounded border px-2 py-1 font-mono"
                          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                        />
                      </label>
                    </div>
                  )}

                  <label className="block">
                    <span className="mb-1 block font-semibold">Auditor Rationale</span>
                    <textarea
                      rows={3}
                      value={overrideRationale}
                      onChange={(e) => setOverrideRationale(e.target.value)}
                      placeholder="Document physical inspection reason for updating this sensor observation..."
                      className="w-full rounded border px-2.5 py-1.5"
                      style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                      required
                    />
                  </label>

                  {overrideError && (
                    <div className="rounded border p-2" style={{ color: 'var(--status-fail)' }}>
                      {overrideError}
                    </div>
                  )}
                  {overrideSuccess && (
                    <div className="rounded border p-2" style={{ color: 'var(--status-pass)' }}>
                      {overrideSuccess}
                    </div>
                  )}

                  <button type="submit" disabled={submitting} className="btn-primary text-xs">
                    {submitting ? 'Re-evaluating & Signing…' : 'Record Auditor Override'}
                  </button>
                </form>
              </Tabs.Content>

              <Tabs.Content value="hashes" className="space-y-3 font-mono">
                {[
                  { label: 'SHA-256 Digest', val: item.sha256 },
                  { label: 'pHash (D0 Original)', val: item.phash || 'N/A' },
                  { label: 'pHash (Horizontal Mirror)', val: item.phash_mirror || 'N/A' },
                  { label: 'dHash (Gradient 64-bit)', val: item.dhash || 'N/A' },
                ].map((row) => (
                  <div
                    key={row.label}
                    className="flex items-center justify-between gap-2 rounded border p-2.5"
                    style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}
                  >
                    <div className="min-w-0">
                      <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>
                        {row.label}
                      </div>
                      <div className="truncate text-xs">{row.val}</div>
                    </div>
                    <button
                      type="button"
                      onClick={() => copyText(row.label, row.val)}
                      className="btn-secondary shrink-0"
                      style={{ padding: '4px 8px' }}
                    >
                      {copiedKey === row.label ? <Check size={12} /> : <Copy size={12} />}
                    </button>
                  </div>
                ))}
              </Tabs.Content>
            </div>
          </Tabs.Root>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
