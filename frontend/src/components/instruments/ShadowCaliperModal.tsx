import React, { useEffect, useRef, useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { RotateCcw, Ruler, X } from 'lucide-react';
import { evaluateShadowCaliper, getEvidenceFileUrl } from '../../api';
import { CaliperResult } from '../../types';

interface ShadowCaliperModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  caseId: string;
  evidenceId: string;
  sunCurve: number[][];
  claimedElevDeg?: number | null;
}

type Pt = [number, number];

export const ShadowCaliperModal: React.FC<ShadowCaliperModalProps> = ({
  open,
  onOpenChange,
  caseId,
  evidenceId,
  sunCurve,
  claimedElevDeg,
}) => {
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [imgSize, setImgSize] = useState<{ w: number; h: number }>({ w: 1280, h: 853 });
  const [points, setPoints] = useState<Pt[]>([]);
  const [result, setResult] = useState<CaliperResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPoints([]);
    setResult(null);
    setError(null);
  }, [evidenceId, caseId]);

  const stepLabels = [
    'Click 1: Base of vertical object',
    'Click 2: Top of vertical object',
    'Click 3: Tip of cast shadow',
  ];

  const handleImageLoad = (e: React.SyntheticEvent<HTMLImageElement>) => {
    const el = e.currentTarget;
    if (el.naturalWidth > 0 && el.naturalHeight > 0) {
      setImgSize({ w: el.naturalWidth, h: el.naturalHeight });
    }
  };

  const handleImageClick = async (e: React.MouseEvent<HTMLImageElement>) => {
    if (points.length >= 3 || loading) return;
    const el = e.currentTarget;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    // Map click directly onto natural pixel space so aspect ratio is never distorted.
    const natW = el.naturalWidth || imgSize.w;
    const natH = el.naturalHeight || imgSize.h;
    const px = Number((((e.clientX - rect.left) / rect.width) * natW).toFixed(2));
    const py = Number((((e.clientY - rect.top) / rect.height) * natH).toFixed(2));
    const next = [...points, [px, py] as Pt];
    setPoints(next);
    setError(null);

    if (next.length === 3) {
      setLoading(true);
      try {
        const res = await evaluateShadowCaliper({
          base_xy: next[0],
          top_xy: next[1],
          tip_xy: next[2],
          sun_curve: sunCurve,
          uncertainty_deg: 10.0,
          claimed_elev_deg: claimedElevDeg ?? null,
        });
        setResult(res);
      } catch (err: any) {
        setError(err?.message || 'Caliper calculation failed');
      } finally {
        setLoading(false);
      }
    }
  };

  const reset = () => {
    setPoints([]);
    setResult(null);
    setError(null);
  };

  const strokeW = Math.max(2, Math.round(Math.max(imgSize.w, imgSize.h) / 300));
  const dotR = Math.max(5, Math.round(Math.max(imgSize.w, imgSize.h) / 140));
  const fontSz = Math.max(14, Math.round(Math.max(imgSize.w, imgSize.h) / 55));

  const formatWindows = (windows: CaliperResult['compatible_windows']) => {
    if (!Array.isArray(windows) || windows.length === 0) return 'None on this date';
    return windows
      .map((w) => (typeof w === 'string' ? w : `${w.start_hhmm}-${w.end_hhmm}`))
      .join(', ');
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay
          className="fixed inset-0 z-50"
          style={{ backgroundColor: 'rgba(3, 7, 18, 0.78)' }}
        />
        <Dialog.Content
          className="fixed left-1/2 top-1/2 z-50 max-h-[92vh] w-[94vw] max-w-3xl -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border p-5 shadow-2xl"
          style={{
            backgroundColor: 'var(--bg-card)',
            borderColor: 'var(--border-strong)',
            color: 'var(--text-primary)',
          }}
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <Dialog.Title className="flex items-center gap-2 text-base font-bold">
                <Ruler size={17} style={{ color: 'var(--accent)' }} />
                Perspective-Honest 3-Point Shadow Caliper ({evidenceId})
              </Dialog.Title>
              <Dialog.Description className="mt-1 text-xs" style={{ color: 'var(--text-muted)' }}>
                {points.length < 3
                  ? stepLabels[points.length]
                  : 'Geometry evaluated in true pixel coordinates with ±10° uncalibrated-camera uncertainty.'}
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close Shadow Caliper"
                className="rounded p-1 hover:opacity-75"
                style={{ color: 'var(--text-muted)' }}
              >
                <X size={16} />
              </button>
            </Dialog.Close>
          </div>

          <div className="mt-4 flex justify-center rounded-lg border p-2" style={{ borderColor: 'var(--border-strong)', backgroundColor: 'var(--bg-inset)' }}>
            <div className="relative inline-block max-w-full cursor-crosshair leading-none">
              <img
                ref={imgRef}
                src={getEvidenceFileUrl(caseId, evidenceId)}
                alt={`Shadow caliper canvas for ${evidenceId}`}
                onLoad={handleImageLoad}
                onClick={handleImageClick}
                className="block max-h-[54vh] w-auto max-w-full rounded"
                draggable={false}
              />
              <svg
                viewBox={`0 0 ${imgSize.w} ${imgSize.h}`}
                preserveAspectRatio="xMidYMid meet"
                className="pointer-events-none absolute inset-0 h-full w-full"
              >
                {points.length >= 2 && (
                  <line
                    x1={points[0][0]}
                    y1={points[0][1]}
                    x2={points[1][0]}
                    y2={points[1][1]}
                    stroke="#34D399"
                    strokeWidth={strokeW}
                  />
                )}
                {points.length >= 3 && (
                  <line
                    x1={points[0][0]}
                    y1={points[0][1]}
                    x2={points[2][0]}
                    y2={points[2][1]}
                    stroke="#60A5FA"
                    strokeWidth={strokeW}
                  />
                )}
                {points.map((pt, idx) => (
                  <g key={idx}>
                    <circle
                      cx={pt[0]}
                      cy={pt[1]}
                      r={dotR}
                      fill="#FBBF24"
                      stroke="#090D16"
                      strokeWidth={Math.max(1.5, strokeW * 0.5)}
                    />
                    <text
                      x={pt[0] + dotR + 6}
                      y={pt[1] + fontSz * 0.35}
                      fontSize={fontSz}
                      fontWeight="bold"
                      fill="#FFFFFF"
                      stroke="#090D16"
                      strokeWidth={Math.max(1, fontSz * 0.14)}
                      paintOrder="stroke"
                    >
                      {idx === 0 ? 'Base' : idx === 1 ? 'Top' : 'Tip'}
                    </text>
                  </g>
                ))}
              </svg>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <button type="button" onClick={reset} className="btn-secondary text-xs">
              <RotateCcw size={13} /> Reset Points
            </button>
            <div className="font-mono text-[11px]" style={{ color: 'var(--text-dim)' }}>
              {loading ? 'Computing compatible solar windows...' : `Native frame: ${imgSize.w}×${imgSize.h} px`}
            </div>
          </div>

          {error && (
            <div className="mt-3 rounded border p-2 text-xs" style={{ color: 'var(--status-fail)', borderColor: 'var(--status-fail-border)', backgroundColor: 'var(--status-fail-bg)' }}>
              {error}
            </div>
          )}

          {result && (
            <div
              className="mt-4 rounded-lg border p-3 text-xs"
              style={{
                backgroundColor: 'var(--bg-inset)',
                borderColor: 'var(--border-subtle)',
              }}
            >
              <div className="flex flex-wrap items-center gap-2 font-semibold">
                <span>Derived Solar Elevation Band:</span>
                <span className="font-mono" style={{ color: 'var(--accent)' }}>
                  {result.elev_raw_deg != null ? `${result.elev_raw_deg.toFixed(1)}°` : '--'}
                  {result.elev_band_deg
                    ? ` [${result.elev_band_deg[0].toFixed(1)}° .. ${result.elev_band_deg[1].toFixed(1)}°]`
                    : ''}
                </span>
                <span
                  className={
                    result.status === 'warn'
                      ? 'badge badge-warn'
                      : result.status === 'pass'
                      ? 'badge badge-pass'
                      : 'badge badge-info'
                  }
                >
                  {result.status}
                </span>
              </div>
              <div className="mt-1.5" style={{ color: 'var(--text-muted)' }}>
                Compatible local windows:{' '}
                <span className="font-mono" style={{ color: 'var(--text-primary)' }}>
                  {formatWindows(result.compatible_windows)}
                </span>
              </div>
              <div className="mt-1 text-[11px]" style={{ color: 'var(--text-dim)' }}>
                {result.note}
              </div>
            </div>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
