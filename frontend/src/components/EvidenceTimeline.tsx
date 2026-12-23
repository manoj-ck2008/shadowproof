import React from 'react';
import { FileText, MapPin, ShieldCheck } from 'lucide-react';
import { getThumbnailUrl } from '../api';
import { useAppStore } from '../store';
import { CheckResult, Evidence } from '../types';
import { parseEvidenceWallClock, parseSlipWallClock } from '../utils/time';

interface EvidenceTimelineProps {
  caseId: string;
  evidence: Evidence[];
  results: CheckResult[];
}

export const EvidenceTimeline: React.FC<EvidenceTimelineProps> = ({
  caseId,
  evidence,
  results,
}) => {
  const { openInspector } = useAppStore();

  if (evidence.length === 0) return null;

  const worstStatusFor = (evId: string) => {
    const rel = results.filter((r) => r.evidence_ids.includes(evId));
    if (rel.some((r) => r.status === 'fail')) return 'fail';
    if (rel.some((r) => r.status === 'warn')) return 'warn';
    if (rel.some((r) => r.status === 'pass')) return 'pass';
    return 'info';
  };

  return (
    <section aria-label="Evidence timeline strip" className="card p-3.5">
      <div className="mb-2.5 flex items-center justify-between">
        <div className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          Evidence Strip ({evidence.length} {evidence.length === 1 ? 'item' : 'items'})
        </div>
        <span className="text-[11px]" style={{ color: 'var(--text-dim)' }}>
          Select any item to inspect
        </span>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
        {evidence.map((ev) => {
          const st = worstStatusFor(ev.id);
          const wc =
            ev.kind === 'photo'
              ? parseEvidenceWallClock(ev.exif?.taken_local)
              : parseSlipWallClock(ev.slip?.date, ev.slip?.time);
          const hasGps = ev.exif?.lat != null && ev.exif?.lon != null;
          const hasC2pa = Boolean(ev.c2pa?.present);

          return (
            <button
              key={ev.id}
              type="button"
              onClick={() => openInspector(ev.id, 'summary')}
              className="group flex flex-col overflow-hidden rounded-lg border text-left transition-all hover:brightness-105"
              style={{
                backgroundColor: 'var(--bg-inset)',
                borderColor:
                  st === 'fail'
                    ? 'var(--status-fail-border)'
                    : st === 'warn'
                    ? 'var(--status-warn-border)'
                    : 'var(--border-subtle)',
              }}
            >
              <div className="relative h-28 w-full overflow-hidden" style={{ backgroundColor: 'var(--bg-card)' }}>
                <img
                  src={getThumbnailUrl(caseId, ev.id)}
                  alt={`${ev.id} (${ev.filename})`}
                  className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-105"
                  loading="lazy"
                />
                {hasC2pa && (
                  <span
                    className="badge badge-pass absolute right-1.5 top-1.5"
                    style={{ fontSize: '10px', padding: '1px 5px' }}
                    title="C2PA Content Credentials present"
                  >
                    <ShieldCheck size={10} /> C2PA
                  </span>
                )}
              </div>

              <div className="flex flex-1 flex-col justify-between gap-1.5 p-2">
                <div className="flex items-center justify-between gap-1.5">
                  <span className="truncate text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                    {ev.kind === 'slip' ? (
                      <span className="inline-flex items-center gap-1">
                        <FileText size={11} /> {ev.id}
                      </span>
                    ) : (
                      ev.id
                    )}
                  </span>
                  <span
                    className={`badge badge-${st}`}
                    style={{ fontSize: '9.5px', padding: '1px 5px' }}
                  >
                    {st}
                  </span>
                </div>
                <div
                  className="font-mono text-[10px] leading-tight"
                  style={{ color: 'var(--text-muted)' }}
                >
                  {wc ? `${wc.dateYMD} ${wc.displayFull}` : 'No timestamp'}
                </div>
                <div className="flex items-center justify-between text-[10px]" style={{ color: 'var(--text-dim)' }}>
                  <span className="truncate">{ev.role || ev.kind}</span>
                  {hasGps && (
                    <span className="inline-flex shrink-0 items-center gap-0.5 font-mono">
                      <MapPin size={10} /> GPS
                    </span>
                  )}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
};
