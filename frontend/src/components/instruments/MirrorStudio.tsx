import React, { useState } from 'react';
import { Columns2, FlipHorizontal2, SlidersHorizontal } from 'lucide-react';
import { getDemoPoolImageUrl, getEvidenceFileUrl } from '../../api';
import { BitDiffMatrix } from './BitDiffMatrix';

interface MirrorStudioProps {
  caseId: string;
  pair: Record<string, any>;
}

function transformCssForDihedral(transform: string | undefined, apply: boolean): string | undefined {
  if (!apply) return undefined;
  switch (transform) {
    case 'rot90':
      return 'rotate(-90deg)';
    case 'rot180':
      return 'rotate(180deg)';
    case 'rot270':
      return 'rotate(90deg)';
    case 'horizontal_mirror':
      return 'scaleX(-1)';
    case 'vertical_mirror':
      return 'scaleY(-1)';
    case 'mirror_rot90':
      return 'rotate(-90deg) scaleX(-1)';
    case 'mirror_rot270':
      return 'rotate(90deg) scaleX(-1)';
    default:
      return 'scaleX(-1)';
  }
}

export const MirrorStudio: React.FC<MirrorStudioProps> = ({ caseId, pair }) => {
  const [sliderPct, setSliderPct] = useState(50);
  const [mode, setMode] = useState<'curtain' | 'side_by_side'>('curtain');
  const hasTransform = Boolean(pair?.transform && pair.transform !== 'identical');
  const [applyAlign, setApplyAlign] = useState(Boolean(pair?.mirrored || hasTransform));

  const leftEvId = String(pair?.a || '');
  const rightRaw = String(pair?.b || '');
  const hasColon = rightRaw.includes(':');
  const [rightCaseId, parsedRightEv] = hasColon ? rightRaw.split(':', 2) : ['', rightRaw];
  const isSeedPool =
    rightCaseId === 'seed_pool_prior_claim_992' ||
    parsedRightEv === 'P_HISTORICAL_01' ||
    parsedRightEv === 'P_HIST_01';

  const leftUrl = getEvidenceFileUrl(caseId, leftEvId);
  const rightUrl = isSeedPool
    ? getDemoPoolImageUrl(parsedRightEv)
    : getEvidenceFileUrl(hasColon && rightCaseId ? rightCaseId : caseId, parsedRightEv);
  const alignedTransform = transformCssForDihedral(pair?.transform, applyAlign);

  return (
    <div
      className="mt-3 rounded-lg border p-3"
      style={{
        backgroundColor: 'var(--bg-inset)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
            Mirror Comparison Studio ({leftEvId} vs {rightRaw})
          </div>
          <div className="font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
            Dihedral match: {pair?.transform || 'identical'} · pHash distance {pair?.distance ?? '--'} bits
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setMode(mode === 'curtain' ? 'side_by_side' : 'curtain')}
            className="btn-secondary text-[11px]"
            style={{ padding: '4px 8px' }}
          >
            {mode === 'curtain' ? <Columns2 size={12} /> : <SlidersHorizontal size={12} />}
            {mode === 'curtain' ? 'Side-by-Side' : 'Curtain'}
          </button>
          <button
            type="button"
            onClick={() => setApplyAlign((v) => !v)}
            className="btn-secondary text-[11px]"
            style={{ padding: '4px 8px' }}
          >
            <FlipHorizontal2 size={12} /> {applyAlign ? 'Reset Orientation' : 'Align Orientation'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_195px]">
        <div>
          {mode === 'curtain' ? (
            <div
              className="relative h-56 w-full overflow-hidden rounded-lg border select-none"
              style={{ borderColor: 'var(--border-strong)', backgroundColor: 'var(--bg-card)' }}
            >
              <img
                src={rightUrl}
                alt={`Reference evidence ${rightRaw}`}
                className="h-full w-full object-contain"
                style={{ transform: alignedTransform }}
              />
              <div
                className="absolute inset-0 overflow-hidden"
                style={{ clipPath: `inset(0 ${100 - sliderPct}% 0 0)` }}
              >
                <img
                  src={leftUrl}
                  alt={`Current claim evidence ${leftEvId}`}
                  className="h-full w-full object-contain"
                />
              </div>
              <div
                className="pointer-events-none absolute inset-y-0 w-0.5"
                style={{ left: `${sliderPct}%`, backgroundColor: 'var(--accent)' }}
              />
              <div
                className="absolute left-2 top-2 rounded px-1.5 py-0.5 font-mono text-[10px]"
                style={{ backgroundColor: 'rgba(9,13,22,0.75)', color: '#F8FAFC' }}
              >
                Current: {leftEvId}
              </div>
              <div
                className="absolute right-2 top-2 rounded px-1.5 py-0.5 font-mono text-[10px]"
                style={{ backgroundColor: 'rgba(9,13,22,0.75)', color: '#F8FAFC' }}
              >
                Match: {parsedRightEv} {applyAlign ? '(aligned)' : ''}
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-2">
              <div className="overflow-hidden rounded border" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-card)' }}>
                <img src={leftUrl} alt={leftEvId} className="h-44 w-full object-contain" />
                <div className="px-2 py-1 font-mono text-[10px]" style={{ color: 'var(--text-muted)' }}>
                  Current: {leftEvId}
                </div>
              </div>
              <div className="overflow-hidden rounded border" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-card)' }}>
                <img
                  src={rightUrl}
                  alt={rightRaw}
                  className="h-44 w-full object-contain"
                  style={{ transform: alignedTransform }}
                />
                <div className="px-2 py-1 font-mono text-[10px]" style={{ color: 'var(--text-muted)' }}>
                  Match: {parsedRightEv} {applyAlign ? '(aligned)' : ''}
                </div>
              </div>
            </div>
          )}

          {mode === 'curtain' && (
            <div className="mt-2 flex items-center gap-2">
              <span className="font-mono text-[10px]" style={{ color: 'var(--text-muted)' }}>
                Split
              </span>
              <input
                type="range"
                min={0}
                max={100}
                value={sliderPct}
                onChange={(e) => setSliderPct(Number(e.target.value))}
                aria-label="Mirror comparison split percentage"
                className="w-full accent-blue-500"
              />
              <span className="w-9 text-right font-mono text-[10px]" style={{ color: 'var(--text-muted)' }}>
                {sliderPct}%
              </span>
            </div>
          )}
        </div>

        <BitDiffMatrix
          bitDiffHex={pair?.bit_diff_hex}
          distance={pair?.distance}
          dhashDistance={pair?.dhash_distance}
          transform={pair?.transform}
          orbInliers={pair?.orb?.inliers}
        />
      </div>
    </div>
  );
};
