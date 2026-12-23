import React from 'react';
import {
  Download,
  FileCheck2,
  Loader2,
  ShieldAlert,
  X,
} from 'lucide-react';
import { getBundleDownloadUrl } from '../api';
import { EvidenceTimeline } from '../components/EvidenceTimeline';
import { FindingCard } from '../components/FindingCard';
import { FivePillarMatrix, PILLARS } from '../components/FivePillarMatrix';
import { useAppStore } from '../store';

export const ResultsScreen: React.FC = () => {
  const {
    activeCaseId,
    activeCase,
    evidence,
    results,
    report,
    compareMode,
    compareReport,
    clearCompare,
    streamState,
    errorMessage,
    health,
    activePillarFilter,
    setActivePillarFilter,
    setScreen,
  } = useAppStore();

  const bandClass = (band?: string) => {
    if (band === 'HIGH') return 'badge badge-fail';
    if (band === 'REVIEW') return 'badge badge-warn';
    return 'badge badge-pass';
  };

  const visiblePillars = activePillarFilter
    ? PILLARS.filter((p) => p.key === activePillarFilter)
    : PILLARS;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      {streamState === 'analyzing' && (
        <div
          className="card flex items-center gap-3 p-4 text-xs"
          style={{ borderColor: 'var(--accent)' }}
        >
          <Loader2 size={16} className="animate-spin" style={{ color: 'var(--accent)' }} />
          <span>Streaming deterministic checks and sensor observations…</span>
        </div>
      )}

      {streamState === 'error' && errorMessage && (
        <div
          className="rounded-lg border p-4 text-xs"
          style={{
            backgroundColor: 'var(--status-fail-bg)',
            borderColor: 'var(--status-fail-border)',
            color: 'var(--status-fail)',
          }}
        >
          <div className="flex items-center gap-2 font-semibold">
            <ShieldAlert size={15} /> {errorMessage}
          </div>
        </div>
      )}

      {/* Side-by-Side Case A vs Case B Comparison Strip */}
      {compareMode && report && compareReport && (
        <section className="card border p-4" style={{ borderColor: 'var(--accent)' }}>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--accent)' }}>
              Side-by-Side Benchmark Comparison (Case A vs Case B)
            </h2>
            <button type="button" onClick={clearCompare} className="btn-secondary text-[11px]" style={{ padding: '4px 8px' }}>
              <X size={12} /> Close Compare
            </button>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {[report, compareReport].map((rep) => (
              <div
                key={rep.case.id}
                className="rounded-lg border p-3"
                style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-subtle)' }}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold" style={{ color: 'var(--text-primary)' }}>
                    {rep.case.name}
                  </span>
                  <span className={bandClass(rep.band)}>{rep.band_label}</span>
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2 font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
                  <div>Fails: {rep.material_inconsistencies}</div>
                  <div>Warns: {rep.warnings}</div>
                  <div>Time: {rep.elapsed_ms} ms</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Case Screening Summary Banner */}
      {report && activeCase && (
        <section className="card p-5">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className={bandClass(report.band)}>{report.band_label}</span>
                <span className="badge badge-info font-mono">
                  {report.material_inconsistencies}{' '}
                  {report.material_inconsistencies === 1 ? 'inconsistency' : 'inconsistencies'} ·{' '}
                  {report.warnings} {report.warnings === 1 ? 'warning' : 'warnings'}
                </span>
                {typeof report.triage_score === 'number' && report.triage_score > 0 && (
                  <span
                    className="badge badge-source font-mono"
                    title="Relative triage queue ordering aid only; does not determine the review band"
                  >
                    Triage {report.triage_score}
                  </span>
                )}
                <span className="badge badge-source font-mono">
                  {report.elapsed_ms} ms · AI: {report.ai_status}
                </span>
              </div>
              <h1 className="mt-2 text-lg font-bold" style={{ color: 'var(--text-primary)' }}>
                {activeCase.name}
                {activeCase.recycler && !activeCase.name.includes(activeCase.recycler)
                  ? ` · ${activeCase.recycler}`
                  : ''}
              </h1>
              <div className="mt-1 flex flex-wrap items-center gap-3 font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
                <span>Digest ({report.canon_version || 'v1'}): {report.report_hash.slice(0, 16)}…</span>
                {report.signature && (
                  <span>Ed25519 Key: {report.signature.key_fingerprint}</span>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <a
                href={getBundleDownloadUrl(activeCase.id)}
                className="btn-secondary text-xs"
              >
                <Download size={14} /> .spbundle.zip
              </a>
              <button
                type="button"
                onClick={() => setScreen('report')}
                className="btn-primary text-xs"
              >
                <FileCheck2 size={14} /> Signed Audit Dossier
              </button>
            </div>
          </div>
        </section>
      )}

      {/* 5-Pillar Filter Matrix */}
      {results.length > 0 && (
        <FivePillarMatrix
          results={results}
          activeFilter={activePillarFilter}
          onSelectFilter={setActivePillarFilter}
        />
      )}

      {/* Evidence Filmstrip */}
      {activeCaseId && evidence.length > 0 && (
        <EvidenceTimeline caseId={activeCaseId} evidence={evidence} results={results} />
      )}

      {/* Detailed Findings Grouped by Forensic Pillar */}
      <div className="space-y-6">
        {visiblePillars.map((pillar) => {
          const pillarResults = results.filter((r) => r.question === pillar.key);
          if (pillarResults.length === 0) return null;

          return (
            <section key={pillar.key} className="space-y-3">
              <div className="flex items-center justify-between border-b pb-1.5" style={{ borderColor: 'var(--border-subtle)' }}>
                <h2 className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>
                  Pillar {pillar.number}: {pillar.label}:{' '}
                  <span className="font-normal" style={{ color: 'var(--text-muted)' }}>
                    {pillar.question}
                  </span>
                </h2>
                {activePillarFilter && (
                  <button
                    type="button"
                    onClick={() => setActivePillarFilter(null)}
                    className="btn-secondary text-[11px]"
                    style={{ padding: '3px 8px' }}
                  >
                    Show All Pillars
                  </button>
                )}
              </div>

              <div className="space-y-3">
                {pillarResults.map((res, idx) => (
                  <FindingCard
                    key={`${res.id}-${idx}`}
                    result={res}
                    caseId={activeCaseId || ''}
                    plantLat={activeCase?.plant_lat || 0}
                    plantLon={activeCase?.plant_lon || 0}
                    offlineMode={health?.offline_mode ?? true}
                    plantPassM={Number(report?.thresholds?.geo?.plant_pass_m ?? 150)}
                    plantWarnM={Number(report?.thresholds?.geo?.plant_warn_m ?? 500)}
                    plantPolygonGeojson={activeCase?.plant_polygon_geojson ?? null}
                  />
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
};
