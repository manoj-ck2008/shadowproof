import React from 'react';

interface GeoPoint {
  evidence_id: string;
  lat: number;
  lon: number;
  distance_m?: number;
  bearing_deg?: number;
  compass?: string;
  nearest_place?: string | null;
  inside_polygon?: boolean;
}

interface GeoLeg {
  from: string;
  to: string;
  km: number;
  road_km?: number;
  minutes: number;
  kmh: number;
  road_kmh?: number;
  distinct_devices?: boolean;
  status: string;
}

interface OfflineTacticalRadarProps {
  plantLat: number;
  plantLon: number;
  points: GeoPoint[];
  legs: GeoLeg[];
  plantPassM?: number;
  plantWarnM?: number;
}

export const OfflineTacticalRadar: React.FC<OfflineTacticalRadarProps> = ({
  plantLat,
  plantLon,
  points,
  legs,
  plantPassM = 150,
  plantWarnM = 500,
}) => {
  const cosLat = Math.max(0.15, Math.cos((plantLat * Math.PI) / 180));
  const allLats = [plantLat, ...points.map((p) => p.lat)];
  const allLons = [plantLon, ...points.map((p) => p.lon)];
  const minLat = Math.min(...allLats);
  const maxLat = Math.max(...allLats);
  const minLon = Math.min(...allLons);
  const maxLon = Math.max(...allLons);

  const latSpan = Math.max(0.005, maxLat - minLat);
  const lonSpan = Math.max(0.005, (maxLon - minLon) * cosLat);

  const W = 520;
  const H = 220;
  const pad = 34;

  const project = (lat: number, lon: number): [number, number] => {
    const x = pad + (((lon - minLon) * cosLat) / lonSpan) * (W - pad * 2);
    const y = H - pad - ((lat - minLat) / latSpan) * (H - pad * 2);
    return [x, y];
  };

  const [px, py] = project(plantLat, plantLon);
  const ptMap = new Map<string, [number, number]>();
  points.forEach((p) => ptMap.set(p.evidence_id, project(p.lat, p.lon)));

  return (
    <div
      className="rounded-lg border p-2.5"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div className="mb-1.5 flex items-center justify-between text-[11px]">
        <span className="font-semibold" style={{ color: 'var(--text-primary)' }}>
          Offline Spatial Coordinate Plot (Zero External Tiles)
        </span>
        <span className="font-mono" style={{ color: 'var(--text-muted)' }}>
          Plant: {plantLat.toFixed(4)}, {plantLon.toFixed(4)}
        </span>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full rounded border"
        style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-subtle)' }}
        role="img"
        aria-label="Offline geospatial coordinate plot between plant and photo capture sites"
      >
        {/* Grid lines */}
        {[0.25, 0.5, 0.75].map((f) => (
          <g key={f}>
            <line
              x1={pad}
              y1={H * f}
              x2={W - pad}
              y2={H * f}
              stroke="var(--border-subtle)"
              strokeDasharray="2 3"
            />
            <line
              x1={W * f}
              y1={pad}
              x2={W * f}
              y2={H - pad}
              stroke="var(--border-subtle)"
              strokeDasharray="2 3"
            />
          </g>
        ))}

        {/* Legs */}
        {legs.map((leg, i) => {
          const a = ptMap.get(leg.from);
          const b = ptMap.get(leg.to);
          if (!a || !b) return null;
          const col =
            leg.status === 'fail'
              ? 'var(--status-fail)'
              : leg.status === 'warn'
              ? 'var(--status-warn)'
              : 'var(--status-pass)';
          const mx = (a[0] + b[0]) / 2;
          const my = (a[1] + b[1]) / 2;
          return (
            <g key={i}>
              <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={col} strokeWidth={2.2} strokeDasharray="5 3" />
              <text x={mx} y={my - 5} textAnchor="middle" fontSize="9.5" fontWeight="600" fill={col}>
                {leg.km} km / {leg.minutes}m ({leg.kmh} km/h)
              </text>
            </g>
          );
        })}

        {/* Plant marker */}
        <circle cx={px} cy={py} r={14} fill="var(--status-info-bg)" stroke="var(--accent)" strokeWidth={1.5} />
        <rect x={px - 4} y={py - 4} width={8} height={8} fill="var(--accent)" rx={1.5} />
        <text x={px + 10} y={py + 4} fontSize="10" fontWeight="700" fill="var(--accent)">
          Registered Plant
        </text>

        {/* Evidence pins */}
        {points.map((pt) => {
          const [ex, ey] = project(pt.lat, pt.lon);
          const distM = pt.distance_m ?? 0;
          const col =
            !pt.inside_polygon && distM > plantWarnM
              ? 'var(--status-fail)'
              : !pt.inside_polygon && distM > plantPassM
              ? 'var(--status-warn)'
              : 'var(--status-pass)';
          return (
            <g key={pt.evidence_id}>
              <circle cx={ex} cy={ey} r={5.5} fill={col} stroke="var(--bg-card)" strokeWidth={1.5} />
              <text x={ex + 8} y={ey - 4} fontSize="10" fontWeight="600" fill="var(--text-primary)">
                {pt.evidence_id}
                {pt.nearest_place ? ` (${pt.nearest_place})` : ''}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
