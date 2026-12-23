import React, { useMemo, useState } from 'react';
import { Ruler } from 'lucide-react';
import { AzimuthCompass } from './AzimuthCompass';
import { ShadowCaliperModal } from './ShadowCaliperModal';

interface SolarObservatoryProps {
  caseId: string;
  evidenceId: string;
  data: Record<string, any>;
}

function formatMinutesHHMM(mins: number): string {
  const clamped = Math.max(0, Math.min(1439, Math.round(mins)));
  const h = Math.floor(clamped / 60);
  const m = clamped % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}

export const SolarObservatory: React.FC<SolarObservatoryProps> = ({
  caseId,
  evidenceId,
  data,
}) => {
  const rawCurve: number[][] = Array.isArray(data?.sun_curve) ? data.sun_curve : [];
  const captureMinutes: number = typeof data?.capture_minutes === 'number' ? data.capture_minutes : 720;
  const captureElev: number = typeof data?.capture_elev === 'number' ? data.capture_elev : 0;
  const sunAzimuth: number | null = typeof data?.capture_azimuth_deg === 'number' ? data.capture_azimuth_deg : null;
  const expectedShadowBearing: number | null =
    typeof data?.expected_shadow_bearing_deg === 'number' ? data.expected_shadow_bearing_deg : null;
  const expectedShadowRatio: number | null =
    typeof data?.expected_shadow_ratio === 'number' ? data.expected_shadow_ratio : null;

  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const [caliperOpen, setCaliperOpen] = useState(false);

  const useFullDay = captureMinutes < 240 || captureMinutes > 1260;
  const minMin = useFullDay ? 0 : 240;
  const maxMin = useFullDay ? 1440 : 1260;
  const minElev = useFullDay ? -60 : -25;
  const maxElev = 90;

  const visibleCurve = useMemo(
    () => rawCurve.filter((pt) => pt.length >= 2 && pt[0] >= minMin && pt[0] <= maxMin),
    [rawCurve, minMin, maxMin]
  );

  if (visibleCurve.length === 0) {
    return null;
  }

  const W = 560;
  const H = 190;
  const padL = 42;
  const padR = 16;
  const padT = 18;
  const padB = 28;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;

  const xForMin = (m: number) => padL + ((Math.max(minMin, Math.min(maxMin, m)) - minMin) / (maxMin - minMin)) * innerW;
  const yForElev = (e: number) =>
    padT + ((maxElev - Math.max(minElev, Math.min(maxElev, e))) / (maxElev - minElev)) * innerH;

  const polylinePoints = visibleCurve
    .map((pt) => `${xForMin(pt[0]).toFixed(1)},${yForElev(pt[1]).toFixed(1)}`)
    .join(' ');

  const horizonY = yForElev(0);
  const twilightY = yForElev(-6);
  const capX = xForMin(captureMinutes);
  const capY = yForElev(captureElev);

  const hovered = hoverIdx != null && visibleCurve[hoverIdx] ? visibleCurve[hoverIdx] : null;
  const tzOffset = data?.tz_offset || '+05:30';

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * W;
    const clampedX = Math.max(padL, Math.min(W - padR, relX));
    const targetMin = minMin + ((clampedX - padL) / innerW) * (maxMin - minMin);
    let bestI = 0;
    let bestD = Infinity;
    visibleCurve.forEach((pt, idx) => {
      const d = Math.abs(pt[0] - targetMin);
      if (d < bestD) {
        bestD = d;
        bestI = idx;
      }
    });
    setHoverIdx(bestI);
  };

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
            Solar Observatory ({data?.sunrise || '--'} sunrise · {data?.sunset || '--'} sunset · {tzOffset})
          </div>
          <div className="font-mono text-[11px]" style={{ color: 'var(--text-muted)' }}>
            {hovered
              ? `Scrubbed: ${formatMinutesHHMM(hovered[0])} (${tzOffset}) · Elev ${hovered[1].toFixed(1)}°${
                  hovered[2] != null ? ` · Az ${hovered[2].toFixed(1)}°` : ''
                }`
              : `Stamped capture: ${formatMinutesHHMM(captureMinutes)} (${tzOffset}) · Elev ${captureElev.toFixed(1)}°`}
          </div>
        </div>

        <button
          type="button"
          onClick={() => setCaliperOpen(true)}
          className="btn-secondary text-xs"
          style={{ padding: '5px 10px' }}
        >
          <Ruler size={13} /> Open 3-Point Shadow Caliper
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_190px]">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="w-full cursor-crosshair select-none rounded border"
          style={{
            backgroundColor: 'var(--bg-card)',
            borderColor: 'var(--border-subtle)',
          }}
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setHoverIdx(null)}
          role="img"
          aria-label="Interactive solar elevation curve across capture day"
        >
          {/* Night background below twilight */}
          <rect
            x={padL}
            y={twilightY}
            width={innerW}
            height={padT + innerH - twilightY}
            fill="var(--status-info-bg)"
            opacity={0.45}
          />
          {/* Civil twilight band 0 to -6 */}
          <rect
            x={padL}
            y={horizonY}
            width={innerW}
            height={twilightY - horizonY}
            fill="var(--status-warn-bg)"
            opacity={0.65}
          />

          {/* Horizon line (0 deg) */}
          <line
            x1={padL}
            y1={horizonY}
            x2={W - padR}
            y2={horizonY}
            stroke="var(--border-strong)"
            strokeDasharray="4 3"
          />
          <text x={padL - 5} y={horizonY + 3} textAnchor="end" fontSize="9" fill="var(--text-muted)">
            0°
          </text>
          <text x={padL - 5} y={yForElev(45) + 3} textAnchor="end" fontSize="9" fill="var(--text-muted)">
            45°
          </text>
          <text x={padL - 5} y={yForElev(90) + 5} textAnchor="end" fontSize="9" fill="var(--text-muted)">
            90°
          </text>

          {/* Hour ticks */}
          {(useFullDay ? [0, 240, 480, 720, 960, 1200, 1440] : [360, 540, 720, 900, 1080, 1200]).map((m) => (
            <g key={m}>
              <line
                x1={xForMin(m)}
                y1={padT}
                x2={xForMin(m)}
                y2={padT + innerH}
                stroke="var(--border-subtle)"
                strokeWidth={1}
              />
              <text
                x={xForMin(m)}
                y={H - 8}
                textAnchor="middle"
                fontSize="9"
                fill="var(--text-muted)"
              >
                {m === 1440 ? '24:00' : formatMinutesHHMM(m)}
              </text>
            </g>
          ))}

          {/* Solar elevation curve */}
          <polyline
            fill="none"
            stroke="var(--status-warn)"
            strokeWidth={2.5}
            points={polylinePoints}
          />

          {/* Hovered scrub crosshair */}
          {hovered && (
            <g>
              <line
                x1={xForMin(hovered[0])}
                y1={padT}
                x2={xForMin(hovered[0])}
                y2={padT + innerH}
                stroke="var(--text-muted)"
                strokeWidth={1}
                strokeDasharray="2 2"
              />
              <circle
                cx={xForMin(hovered[0])}
                cy={yForElev(hovered[1])}
                r={4.5}
                fill="var(--text-primary)"
              />
            </g>
          )}

          {/* Claimed capture point */}
          <line
            x1={capX}
            y1={padT}
            x2={capX}
            y2={padT + innerH}
            stroke="var(--accent)"
            strokeWidth={1.5}
            strokeDasharray="3 2"
          />
          <circle
            cx={capX}
            cy={capY}
            r={6}
            fill={captureElev < 0 ? 'var(--status-fail)' : 'var(--accent)'}
            stroke="var(--bg-card)"
            strokeWidth={2}
          />
        </svg>

        <AzimuthCompass
          sunAzimuthDeg={hovered && hovered[2] != null ? hovered[2] : sunAzimuth}
          expectedShadowBearingDeg={
            hovered && hovered[2] != null ? (hovered[2] + 180) % 360 : expectedShadowBearing
          }
          shadowRatio={
            hovered && hovered[1] > 1
              ? 1 / Math.tan((hovered[1] * Math.PI) / 180)
              : expectedShadowRatio
          }
          captureElevDeg={hovered ? hovered[1] : captureElev}
          compact
        />
      </div>

      <ShadowCaliperModal
        open={caliperOpen}
        onOpenChange={setCaliperOpen}
        caseId={caseId}
        evidenceId={evidenceId}
        sunCurve={rawCurve}
        claimedElevDeg={captureElev}
      />
    </div>
  );
};
