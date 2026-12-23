import React from 'react';
import { CheckResult, QuestionGroup } from '../types';

export interface PillarMeta {
  key: QuestionGroup;
  number: string;
  label: string;
  question: string;
}

export const PILLARS: PillarMeta[] = [
  {
    key: 'light',
    number: '1',
    label: 'Light & Weather',
    question: 'Does the light match the clock?',
  },
  {
    key: 'numbers',
    number: '2',
    label: 'Numbers & Energy',
    question: 'Do mass, capacity & kWh add up?',
  },
  {
    key: 'images',
    number: '3',
    label: 'Image History',
    question: 'Have these images appeared before?',
  },
  {
    key: 'places_times',
    number: '4',
    label: 'Places & Times',
    question: 'Do GPS & travel speeds fit physics?',
  },
  {
    key: 'provenance',
    number: '5',
    label: 'Digital Provenance',
    question: 'Are Content Credentials present?',
  },
];

interface FivePillarMatrixProps {
  results: CheckResult[];
  activeFilter: string | null;
  onSelectFilter: (pillar: string | null) => void;
}

export const FivePillarMatrix: React.FC<FivePillarMatrixProps> = ({
  results,
  activeFilter,
  onSelectFilter,
}) => {
  return (
    <section className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-5" aria-label="Five forensic pillars">
      {PILLARS.map((pillar) => {
        const groupResults = results.filter((r) => r.question === pillar.key);
        const failCount = groupResults.filter((r) => r.status === 'fail').length;
        const warnCount = groupResults.filter((r) => r.status === 'warn').length;
        const passCount = groupResults.filter((r) => r.status === 'pass').length;
        const infoCount = groupResults.filter((r) => r.status === 'info').length;

        const isActive = activeFilter === pillar.key;

        let borderCol = 'var(--border-subtle)';
        let topBadge = <span className="badge badge-info">info ({infoCount})</span>;
        if (failCount > 0) {
          borderCol = 'var(--status-fail-border)';
          topBadge = <span className="badge badge-fail">{failCount} fail</span>;
        } else if (warnCount > 0) {
          borderCol = 'var(--status-warn-border)';
          topBadge = <span className="badge badge-warn">{warnCount} warn</span>;
        } else if (passCount > 0) {
          borderCol = 'var(--status-pass-border)';
          topBadge = <span className="badge badge-pass">{passCount} aligned</span>;
        }

        return (
          <button
            key={pillar.key}
            type="button"
            onClick={() => onSelectFilter(isActive ? null : pillar.key)}
            className="card flex flex-col justify-between gap-2 p-3 text-left transition-all hover:brightness-105"
            style={{
              borderColor: isActive ? 'var(--accent)' : borderCol,
              boxShadow: isActive ? '0 0 0 1px var(--accent)' : undefined,
            }}
          >
            <div className="flex items-center justify-between gap-1.5">
              <span className="font-mono text-[11px] font-semibold uppercase" style={{ color: 'var(--text-muted)' }}>
                Pillar {pillar.number}
              </span>
              {topBadge}
            </div>
            <div>
              <div className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                {pillar.label}
              </div>
              <div className="mt-0.5 text-[11px]" style={{ color: 'var(--text-muted)' }}>
                {pillar.question}
              </div>
            </div>
            <div className="flex items-center gap-2 font-mono text-[10px]" style={{ color: 'var(--text-dim)' }}>
              <span>{groupResults.length} {groupResults.length === 1 ? 'check' : 'checks'}</span>
              {infoCount > 0 && <span>· {infoCount} info</span>}
            </div>
          </button>
        );
      })}
    </section>
  );
};
