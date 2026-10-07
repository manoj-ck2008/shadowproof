import React from 'react';

interface SunCurveProps {
  sunCurve: [number, number][]; // [minute, elevation_deg]
  captureMinutes: number;
  captureElev: number;
  captureTimeStr: string;
}

export const SunCurveChart: React.FC<SunCurveProps> = ({
  sunCurve,
  captureMinutes,
  captureElev,
  captureTimeStr,
}) => {
  if (!sunCurve || sunCurve.length === 0) return null;

  const width = 560;
  const height = 180;
  const padding = { top: 20, right: 30, bottom: 25, left: 40 };

  const minElev = -60;
  const maxElev = 90;

  const xScale = (minute: number) => {
    return padding.left + (minute / 1440) * (width - padding.left - padding.right);
  };

  const yScale = (elev: number) => {
    const clamped = Math.max(minElev, Math.min(maxElev, elev));
    const ratio = (clamped - minElev) / (maxElev - minElev);
    return height - padding.bottom - ratio * (height - padding.top - padding.bottom);
  };

  // Build SVG path
  const pathData = sunCurve
    .map((point, index) => {
      const x = xScale(point[0]);
      const y = yScale(point[1]);
      return `${index === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(' ');

  const markerX = xScale(captureMinutes);
  const markerY = yScale(captureElev);
  const horizonY = yScale(0);
  const twilightY = yScale(-6);

  return (
    <div style={{
      backgroundColor: 'rgba(0, 0, 0, 0.25)',
      border: '1px solid var(--border-subtle)',
      borderRadius: 'var(--radius-md)',
      padding: '12px',
      marginTop: '12px',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: 'var(--text-muted)', marginBottom: '8px' }}>
        <span>Solar Elevation Trajectory (Astral Model)</span>
        <span style={{ fontFamily: 'var(--font-mono)' }}>
          Capture: {captureTimeStr} ({captureElev > 0 ? `+${captureElev.toFixed(1)}` : captureElev.toFixed(1)}°)
        </span>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: '100%', height: 'auto', overflow: 'visible' }}>
        {/* Grid and Axis Lines */}
        {/* Horizon (0 deg) */}
        <line
          x1={padding.left}
          y1={horizonY}
          x2={width - padding.right}
          y2={horizonY}
          stroke="#475569"
          strokeDasharray="4 4"
          strokeWidth="1"
        />
        <text x={padding.left - 6} y={horizonY + 4} fill="#64748b" fontSize="10" textAnchor="end" fontFamily="var(--font-mono)">
          0°
        </text>

        {/* Twilight boundary (-6 deg) */}
        <line
          x1={padding.left}
          y1={twilightY}
          x2={width - padding.right}
          y2={twilightY}
          stroke="#f59e0b"
          strokeDasharray="2 4"
          strokeWidth="1"
          opacity="0.6"
        />
        <text x={padding.left - 6} y={twilightY + 4} fill="#d97706" fontSize="10" textAnchor="end" fontFamily="var(--font-mono)">
          -6°
        </text>

        {/* High Noon reference (+60 deg) */}
        <line
          x1={padding.left}
          y1={yScale(60)}
          x2={width - padding.right}
          y2={yScale(60)}
          stroke="#334155"
          strokeWidth="0.5"
        />
        <text x={padding.left - 6} y={yScale(60) + 4} fill="#64748b" fontSize="10" textAnchor="end" fontFamily="var(--font-mono)">
          60°
        </text>

        {/* Time X-axis labels */}
        {[0, 360, 720, 1080, 1440].map((m) => {
          const x = xScale(m);
          const hours = m / 60;
          const label = `${String(hours).padStart(2, '0')}:00`;
          return (
            <g key={m}>
              <line x1={x} y1={height - padding.bottom} x2={x} y2={height - padding.bottom + 4} stroke="#475569" />
              <text x={x} y={height - padding.bottom + 16} fill="#64748b" fontSize="10" textAnchor="middle" fontFamily="var(--font-mono)">
                {label}
              </text>
            </g>
          );
        })}

        {/* Solar Curve */}
        <path d={pathData} fill="none" stroke="#38bdf8" strokeWidth="2.5" strokeLinecap="round" />

        {/* Capture Event Marker */}
        <line
          x1={markerX}
          y1={padding.top}
          x2={markerX}
          y2={height - padding.bottom}
          stroke="#ef4444"
          strokeDasharray="3 3"
          strokeWidth="1.5"
        />
        <circle cx={markerX} cy={markerY} r="5" fill="#ef4444" stroke="#ffffff" strokeWidth="1.5" />

        {/* Marker Callout */}
        <rect
          x={Math.min(width - padding.right - 90, Math.max(padding.left, markerX - 45))}
          y={Math.max(padding.top - 16, markerY - 26)}
          width="90"
          height="20"
          rx="4"
          fill="#1e293b"
          stroke="#ef4444"
          strokeWidth="1"
        />
        <text
          x={Math.min(width - padding.right - 45, Math.max(padding.left + 45, markerX))}
          y={Math.max(padding.top - 3, markerY - 13)}
          fill="#f8fafc"
          fontSize="10"
          fontWeight="600"
          textAnchor="middle"
          fontFamily="var(--font-mono)"
        >
          {captureTimeStr} ({captureElev.toFixed(1)}°)
        </text>
      </svg>
    </div>
  );
};
