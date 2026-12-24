import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowLeftRight,
  Building2,
  Calendar,
  FolderUp,
  Loader2,
  Play,
  PlusCircle,
  Scale,
  UploadCloud,
} from 'lucide-react';
import {
  createCase,
  fetchDemoCases,
  importCaseZip,
  loadDemoCase,
  uploadEvidence,
} from '../api';
import { useAppStore } from '../store';
import { DemoCaseMeta } from '../types';

export const CasePickerScreen: React.FC = () => {
  const { config, startAnalysis, startCompareAB, loadQueue, setScreen } = useAppStore();

  const [demoCases, setDemoCases] = useState<DemoCaseMeta[]>([]);
  const [loadingKey, setLoadingKey] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const zipRef = useRef<HTMLInputElement | null>(null);
  const [zipProfile, setZipProfile] = useState('ewaste_cpcb_in');
  const [zipLoading, setZipLoading] = useState(false);

  const [showCustom, setShowCustom] = useState(false);
  const [name, setName] = useState('');
  const [recycler, setRecycler] = useState('');
  const [profileId, setProfileId] = useState('ewaste_cpcb_in');
  const [lat, setLat] = useState('22.7196');
  const [lon, setLon] = useState('75.8577');
  const [capT, setCapT] = useState('120');
  const [claimedMonT, setClaimedMonT] = useState('85');
  const [claimedBundleT, setClaimedBundleT] = useState('22.4');
  const [electricityKwh, setElectricityKwh] = useState('');
  const [processType, setProcessType] = useState('unspecified');
  const [period, setPeriod] = useState('2026-10');
  const [photos, setPhotos] = useState<File[]>([]);
  const [slips, setSlips] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    fetchDemoCases(true)
      .then(setDemoCases)
      .catch((err) => setErrorMsg(err.message));
  }, []);

  const handleLoadDemo = async (key: string) => {
    setLoadingKey(key);
    setErrorMsg(null);
    try {
      const caseId = await loadDemoCase(key);
      startAnalysis(caseId);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to start demo');
      setLoadingKey(null);
    }
  };

  const handleZipImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setZipLoading(true);
    setErrorMsg(null);
    try {
      const res = await importCaseZip(file, zipProfile);
      await loadQueue();
      startAnalysis(res.case_id);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to import ZIP archive');
    } finally {
      setZipLoading(false);
      if (zipRef.current) zipRef.current.value = '';
    }
  };

  const handleCreateCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !recycler.trim()) {
      setErrorMsg('Please enter a case name and recycler name');
      return;
    }
    if (photos.length === 0 && slips.length === 0) {
      setErrorMsg('Please attach at least one site photo or weighbridge slip');
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const newCase = await createCase({
        name,
        recycler,
        profile_id: profileId,
        plant_lat: parseFloat(lat),
        plant_lon: parseFloat(lon),
        capacity_t_per_month: parseFloat(capT),
        claimed_monthly_t: parseFloat(claimedMonT),
        claimed_bundle_t: parseFloat(claimedBundleT),
        monthly_electricity_kwh: electricityKwh.trim() ? parseFloat(electricityKwh) : null,
        process_type: processType,
        period,
      });

      const allFiles = [...photos, ...slips];
      const allKinds = [
        ...photos.map(() => 'photo'),
        ...slips.map(() => 'slip'),
      ];
      await uploadEvidence(newCase.id, allFiles, allKinds);
      await loadQueue();
      startAnalysis(newCase.id);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to create custom case');
      setSubmitting(false);
    }
  };

  const profiles = config?.profiles || [
    { profile_id: 'ewaste_cpcb_in', display_name: 'India CPCB E-Waste EPR', jurisdiction: 'IN' },
    { profile_id: 'plastic_epr_in', display_name: 'India Plastic EPR', jurisdiction: 'IN' },
    { profile_id: 'battery_epr', display_name: 'Battery EPR Audit', jurisdiction: 'Global' },
    { profile_id: 'carbon_mrv', display_name: 'Carbon MRV Field Audit', jurisdiction: 'Global' },
    { profile_id: 'generic_field_audit', display_name: 'Generic OSINT Field Audit', jurisdiction: 'Universal' },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Hero Banner */}
      <section className="card p-6">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div>
            <div className="font-mono text-xs uppercase tracking-wider" style={{ color: 'var(--accent)' }}>
              Physical &amp; Documentary Evidence Screening
            </div>
            <h1 className="mt-1 text-2xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
              Check recycling &amp; field evidence against physics
            </h1>
            <p className="mt-2 max-w-2xl text-sm" style={{ color: 'var(--text-muted)' }}>
              Every finding cross-checks two independent facts: solar geometry vs EXIF clock, net mass vs
              utility electricity, GPS speed vs road physics, rotated/mirrored/cropped photo reuse, and
              C2PA Content Credentials.
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <button type="button" onClick={() => void startCompareAB()} className="btn-primary text-xs">
              <ArrowLeftRight size={14} /> Compare Case A vs Case B
            </button>
            <button type="button" onClick={() => setScreen('capture')} className="btn-secondary text-xs">
              Field Capture
            </button>
          </div>
        </div>
      </section>

      {errorMsg && (
        <div
          className="rounded-lg border px-4 py-3 text-xs"
          style={{
            backgroundColor: 'var(--status-fail-bg)',
            borderColor: 'var(--status-fail-border)',
            color: 'var(--status-fail)',
          }}
        >
          {errorMsg}
        </div>
      )}

      {/* Demo Cases */}
      <section className="space-y-3">
        <div className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          1. Reference Calibration Bundles (Zero-Key Offline Ready)
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {demoCases.map((c) => {
            const isFixture = (c as any).group === 'fixture' || c.key === 'caseC' || c.key === 'caseD';
            return (
            <div key={c.key} className="card flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h2 className="text-base font-bold" style={{ color: 'var(--text-primary)' }}>
                    {c.name}
                  </h2>
                  <span
                    className={`badge ${
                      c.key === 'caseA'
                        ? 'badge-fail'
                        : isFixture
                        ? 'badge-warn'
                        : 'badge-pass'
                    }`}
                  >
                    {c.key === 'caseA'
                      ? 'Anomalies Expected'
                      : isFixture
                      ? 'Calibration Fixture'
                      : 'Consistent Bundle'}
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed" style={{ color: 'var(--text-muted)' }}>
                  {c.blurb}
                </p>
                <div className="mt-4 grid grid-cols-2 gap-2 font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
                  <div className="flex items-center gap-1.5">
                    <Building2 size={12} /> {c.recycler || '--'}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Calendar size={12} /> {c.period || '--'}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Scale size={12} /> {c.declared_bundle_t ?? '--'} t claimed
                  </div>
                  <div>
                    {c.photo_count ?? 0} {(c.photo_count ?? 0) === 1 ? 'photo' : 'photos'} · {c.slip_count ?? 0} {(c.slip_count ?? 0) === 1 ? 'slip' : 'slips'}
                  </div>
                </div>
              </div>

              <button
                type="button"
                disabled={loadingKey !== null}
                onClick={() => void handleLoadDemo(c.key)}
                className="btn-secondary mt-5 w-full justify-center text-xs"
              >
                {loadingKey === c.key ? (
                  <>
                    <Loader2 size={14} className="animate-spin" /> Loading &amp; Analyzing…
                  </>
                ) : (
                  <>
                    <Play size={14} /> Run Forensic Screening
                  </>
                )}
              </button>
            </div>
            );
          })}
        </div>
      </section>

      {/* Bundle ZIP Import */}
      <section className="card p-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-bold" style={{ color: 'var(--text-primary)' }}>
              <FolderUp size={16} style={{ color: 'var(--accent)' }} />
              2. Import Pre-Packaged Evidence Bundle (.zip)
            </h2>
            <p className="mt-1 text-xs" style={{ color: 'var(--text-muted)' }}>
              Supports directories containing <code className="font-mono">case.json</code> plus field JPG/PNGs and weighbridge slips.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={zipProfile}
              onChange={(e) => setZipProfile(e.target.value)}
              className="rounded border px-2.5 py-1.5 text-xs"
              style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)', color: 'var(--text-primary)' }}
              aria-label="Select domain profile for imported archive"
            >
              {profiles.map((p) => (
                <option key={p.profile_id} value={p.profile_id}>
                  {p.display_name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => zipRef.current?.click()}
              disabled={zipLoading}
              className="btn-secondary text-xs"
            >
              <UploadCloud size={14} /> {zipLoading ? 'Importing…' : 'Upload .zip Archive'}
            </button>
            <input
              ref={zipRef}
              type="file"
              accept=".zip,application/zip"
              className="hidden"
              onChange={handleZipImport}
            />
          </div>
        </div>
      </section>

      {/* Custom Case Builder */}
      <section className="card p-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-bold" style={{ color: 'var(--text-primary)' }}>
              <PlusCircle size={16} style={{ color: 'var(--accent)' }} />
              3. Custom Evidence Bundle Screening
            </h2>
            <p className="mt-1 text-xs" style={{ color: 'var(--text-muted)' }}>
              Upload site photographs and weighbridge slips with optional electricity meter &amp; domain profile context.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowCustom((v) => !v)}
            className="btn-secondary text-xs"
          >
            {showCustom ? 'Collapse Form' : 'Open Custom Form'}
          </button>
        </div>

        {showCustom && (
          <form onSubmit={handleCreateCustom} className="mt-5 grid grid-cols-1 gap-4 text-xs sm:grid-cols-2 lg:grid-cols-3">
            <label className="block">
              <span className="mb-1 block font-semibold">Case Name</span>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Batch 2026-10 Inspection"
                className="w-full rounded border px-2.5 py-1.5"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                required
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Recycler / Entity Name</span>
              <input
                type="text"
                value={recycler}
                onChange={(e) => setRecycler(e.target.value)}
                placeholder="Deccan Recyclers Pvt Ltd"
                className="w-full rounded border px-2.5 py-1.5"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
                required
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Domain Profile</span>
              <select
                value={profileId}
                onChange={(e) => setProfileId(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              >
                {profiles.map((p) => (
                  <option key={p.profile_id} value={p.profile_id}>
                    {p.display_name} ({p.jurisdiction})
                  </option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="mb-1 block font-semibold">Plant Latitude</span>
              <input
                type="number"
                step="0.0001"
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Plant Longitude</span>
              <input
                type="number"
                step="0.0001"
                value={lon}
                onChange={(e) => setLon(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Period (YYYY-MM)</span>
              <input
                type="text"
                value={period}
                onChange={(e) => setPeriod(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>

            <label className="block">
              <span className="mb-1 block font-semibold">Permitted Capacity (t/mo)</span>
              <input
                type="number"
                step="0.1"
                value={capT}
                onChange={(e) => setCapT(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Claimed Monthly Tonnage (t)</span>
              <input
                type="number"
                step="0.1"
                value={claimedMonT}
                onChange={(e) => setClaimedMonT(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Claimed Bundle Tonnage (t)</span>
              <input
                type="number"
                step="0.1"
                value={claimedBundleT}
                onChange={(e) => setClaimedBundleT(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>

            <label className="block">
              <span className="mb-1 block font-semibold">Monthly Electricity (kWh, optional)</span>
              <input
                type="number"
                step="1"
                value={electricityKwh}
                onChange={(e) => setElectricityKwh(e.target.value)}
                placeholder="e.g. 6800"
                className="w-full rounded border px-2.5 py-1.5 font-mono"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Processing Method</span>
              <select
                value={processType}
                onChange={(e) => setProcessType(e.target.value)}
                className="w-full rounded border px-2.5 py-1.5"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-strong)' }}
              >
                <option value="unspecified">Unspecified</option>
                <option value="manual_dismantling">Manual Dismantling</option>
                <option value="mechanical_shredding">Mechanical Shredding</option>
                <option value="pcb_recovery">PCB Recovery</option>
                <option value="plastic_extrusion">Plastic Extrusion</option>
              </select>
            </label>

            <div className="sm:col-span-2 lg:col-span-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block rounded-lg border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}>
                <span className="mb-1 block font-semibold">Site Photos (.jpg / .png)</span>
                <input
                  type="file"
                  multiple
                  accept="image/*"
                  onChange={(e) => setPhotos(Array.from(e.target.files || []))}
                  className="w-full text-xs"
                />
              </label>
              <label className="block rounded-lg border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-inset)' }}>
                <span className="mb-1 block font-semibold">Weighbridge Slips (.jpg / .png)</span>
                <input
                  type="file"
                  multiple
                  accept="image/*"
                  onChange={(e) => setSlips(Array.from(e.target.files || []))}
                  className="w-full text-xs"
                />
              </label>
            </div>

            <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
              <button type="submit" disabled={submitting} className="btn-primary text-xs">
                {submitting ? 'Creating & Running Audit…' : 'Submit & Run Forensic Audit'}
              </button>
            </div>
          </form>
        )}
      </section>
    </div>
  );
};
