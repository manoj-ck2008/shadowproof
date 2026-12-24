import React, { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useAppStore } from '../store';
import { CheckResult } from '../types';
import { MirrorStudio } from './instruments/MirrorStudio';
import { RouteMap } from './instruments/RouteMap';
import { SlipEnergyLedger } from './instruments/SlipEnergyLedger';
import { SolarObservatory } from './instruments/SolarObservatory';

interface FindingCardProps {
  result: CheckResult;
  caseId: string;
  plantLat: number;
  plantLon: number;
  offlineMode?: boolean;
  plantPassM?: number;
  plantWarnM?: number;
  plantPolygonGeojson?: Record<string, any> | null;
}

const SOURCE_LABELS: Record<string, string> = {
  deterministic: 'Deterministic Math',
  ai_live: 'AI Observer (Live)',
  ai_cached: 'AI Observer (Cached)',
  heuristic: 'HSV Heuristic (Capped at Warn)',
  sidecar: 'Verified Sidecar',
  offline_unavailable: 'Offline Sensor Unavailable',
  ocr_local: 'Local CPU OCR',
  human_override: 'Human Auditor Override',
};

function tagColor(kind: string, tag?: string | null): string {
  const t = (tag || '').toLowerCase();
  if (kind === 'ai' || t.includes('ai')) return 'var(--source-ai)';
  if (t.includes('heuristic')) return 'var(--source-heuristic)';
  if (t.includes('sidecar') || t.includes('human')) return 'var(--source-sidecar)';
  if (kind === 'calc' || t.includes('computed')) return 'var(--source-computed)';
  return 'var(--source-input)';
}

export const FindingCard: React.FC<FindingCardProps> = ({
  result,
  caseId,
  plantLat,
  plantLon,
  offlineMode = true,
  plantPassM = 150,
  plantWarnM = 500,
  plantPolygonGeojson = null,
}) => {
  const { openInspector } = useAppStore();
  const [expanded, setExpanded] = useState(
    result.status === 'fail' || result.status === 'warn' || result.id === 'geo'
  );

  const primaryEvId = result.evidence_ids?.[0] || '';
  const hasSunCurve = result.id === 'sun_scene' && Array.isArray(result.data?.sun_curve);
  const dupPairs: any[] = result.id === 'duplicate' && Array.isArray(result.data?.pairs)
    ? result.data.pairs
    : [];
  const hasRouteData =
    result.id === 'geo' &&
    Array.isArray(result.data?.points) &&
    result.data.points.length > 0;

  return (
    <article
      className="card overflow-hidden"
      style={{
        borderColor:
          result.status === 'fail'
            ? 'var(--status-fail-border)'
            : result.status === 'warn'
            ? 'var(--status-warn-border)'
            : 'var(--border-subtle)',
      }}
    >
      <div className="p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`badge badge-${result.status}`}>{result.status.toUpperCase()}</span>
            <span className="badge badge-source font-mono">{result.id}</span>
            <span className="badge badge-source">
              {SOURCE_LABELS[result.source] || result.source}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {result.evidence_ids.map((evId) => (
              <button
                key={evId}
                type="button"
                onClick={() => openInspector(evId, 'summary')}
                className="rounded border px-2 py-0.5 font-mono text-[11px] hover:brightness-110"
                style={{
                  backgroundColor: 'var(--bg-inset)',
                  borderColor: 'var(--border-strong)',
                  color: 'var(--accent)',
                }}
                title={`Inspect ${evId}`}
              >
                {evId}
              </button>
            ))}

            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="btn-secondary text-[11px]"
              style={{ padding: '4px 8px' }}
              aria-expanded={expanded}
            >
              {expanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
              {expanded ? 'Hide trace' : 'Show trace'}
            </button>
          </div>
        </div>

        <h3 className="mt-2.5 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
          {result.title}
        </h3>
        <p className="mt-1 whitespace-pre-line text-xs leading-relaxed" style={{ color: 'var(--text-muted)' }}>
          {result.summary}
        </p>

        {/* Embedded Interactive Instruments */}
        {expanded && hasSunCurve && primaryEvId && (
          <SolarObservatory caseId={caseId} evidenceId={primaryEvId} data={result.data} />
        )}

        {expanded &&
          dupPairs.map((pair, idx) => (
            <MirrorStudio key={`${pair.a}-${pair.b}-${idx}`} caseId={caseId} pair={pair} />
          ))}

        {expanded && hasRouteData && (
          <RouteMap
            plantLat={plantLat}
            plantLon={plantLon}
            points={result.data.points}
            legs={result.data.legs || []}
            offlineMode={offlineMode}
            plantPassM={plantPassM}
            plantWarnM={plantWarnM}
            plantPolygonGeojson={plantPolygonGeojson}
          />
        )}

        {expanded && <SlipEnergyLedger result={result} />}

        {/* Step-by-step Derivation Chain */}
        {expanded && result.derivation && result.derivation.length > 0 && (
          <div
            className="mt-3 rounded-lg border p-3"
            style={{
              backgroundColor: 'var(--bg-inset)',
              borderColor: 'var(--border-subtle)',
            }}
          >
            <div className="mb-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-dim)' }}>
              Deterministic Derivation Log
            </div>
            <ol className="space-y-1.5 text-xs">
              {result.derivation.map((step, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span
                    className="mt-0.5 shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold"
                    style={{
                      backgroundColor: 'var(--bg-card-subtle)',
                      color: tagColor(step.kind, step.tag),
                    }}
                  >
                    {step.tag || `[${step.kind}]`}
                  </span>
                  <span className="leading-snug" style={{ color: 'var(--text-primary)' }}>
                    {step.text}
                  </span>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </article>
  );
};
