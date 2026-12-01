import React from 'react';

interface AzimuthCompassProps {
  sunAzimuthDeg?: number | null;
  expectedShadowBearingDeg?: number | null;
  shadowRatio?: number | null;
  captureElevDeg?: number | null;
  compact?: boolean;
}

function polarToXY(cx: number, cy: number, r: number, bearingDeg: number): [number, number] {
  const rad = ((bearingDeg - 90) * Math.PI) / 180;
  return [cx + r * Math.cos(rad), cy + r * Math.sin(rad)];
}

export const AzimuthCompass: React.FC<AzimuthCompassProps> = ({
  sunAzimuthDeg,
  expectedShadowBearingDeg,
  shadowRatio,
  captureElevDeg,
  compact = false,
}) => {
  if (sunAzimuthDeg == null || expectedShadowBearingDeg == null) {
    return null;
  }

  const size = compact ? 150 : 186;
  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.36;

  const [sunX, sunY] = polarToXY(cx, cy, r, sunAzimuthDeg);
  const [shX, shY] = polarToXY(cx, cy, r * 0.92, expectedShadowBearingDeg);

  // +/- 12 deg bearing tolerance sector cone around expected shadow bearing
  const [coneLeftX, coneLeftY] = polarToXY(cx, cy, r * 0.88, expectedShadowBearingDeg - 12);
  const [coneRightX, coneRightY] = polarToXY(cx, cy, r * 0.88, expectedShadowBearingDeg + 12);

  return (
    <div
      className="flex flex-col items-center rounded-lg border p-3"
      style={{
        backgroundColor: 'var(--bg-inset)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div className="mb-1 text-[11px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
        Solar Azimuth Compass
      </div>

      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        role="img"
        aria-label={`Solar azimuth ${sunAzimuthDeg} degrees, expected shadow bearing ${expectedShadowBearingDeg} degrees`}
      >
        <circle
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke="var(--border-strong)"
          strokeWidth={1.5}
          strokeDasharray="3 3"
        />
        <circle cx={cx} cy={cy} r={r * 0.5} fill="none" stroke="var(--border-subtle)" strokeWidth={1} />

        {/* Cardinal ticks */}
        {[
          { label: 'N', deg: 0 },
          { label: 'E', deg: 90 },
          { label: 'S', deg: 180 },
          { label: 'W', deg: 270 },
        ].map((c) => {
          const [tx, ty] = polarToXY(cx, cy, r + 13, c.deg);
          return (
            <text
              key={c.label}
              x={tx}
              y={ty + 3}
              textAnchor="middle"
              fontSize="10"
              fontWeight="600"
              fill="var(--text-dim)"
            >
              {c.label}
            </text>
          );
        })}

        {/* Shadow bearing cone */}
        <path
          d={`M ${cx} ${cy} L ${coneLeftX} ${coneLeftY} A ${r * 0.88} ${r * 0.88} 0 0 1 ${coneRightX} ${coneRightY} Z`}
          fill="var(--status-info-bg)"
          stroke="none"
        />

        {/* Expected shadow vector */}
        <line
          x1={cx}
          y1={cy}
          x2={shX}
          y2={shY}
          stroke="var(--accent)"
          strokeWidth={2.5}
          strokeLinecap="round"
        />
        <circle cx={shX} cy={shY} r={3.5} fill="var(--accent)" />

        {/* Sun direction ray */}
        <line
          x1={cx}
          y1={cy}
          x2={sunX}
          y2={sunY}
          stroke="var(--status-warn)"
          strokeWidth={2}
          strokeDasharray="4 2"
        />
        <circle cx={sunX} cy={sunY} r={6} fill="var(--status-warn)" />
        <circle cx={cx} cy={cy} r={3} fill="var(--text-primary)" />
      </svg>

      <div className="mt-2 grid w-full grid-cols-2 gap-x-2 gap-y-1 font-mono text-[11px]">
        <span style={{ color: 'var(--status-warn)' }}>Sun Az: {sunAzimuthDeg.toFixed(1)}°</span>
        <span style={{ color: 'var(--accent)' }}>Shadow: {expectedShadowBearingDeg.toFixed(1)}°</span>
        {captureElevDeg != null && (
          <span style={{ color: 'var(--text-muted)' }}>Elev: {captureElevDeg.toFixed(1)}°</span>
        )}
        {shadowRatio != null && (
          <span style={{ color: 'var(--text-muted)' }}>L/H: {shadowRatio.toFixed(2)}x</span>
        )}
      </div>
    </div>
  );
};
