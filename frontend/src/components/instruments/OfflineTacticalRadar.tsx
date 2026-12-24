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

  const W = 540;
  const H = 236;
  const padX = 48;
  const padY = 40;

  const project = (lat: number, lon: number): [number, number] => {
    const x = padX + (((lon - minLon) * cosLat) / lonSpan) * (W - padX * 2);
    const y = H - padY - ((lat - minLat) / latSpan) * (H - padY * 2);
    return [x, y];
  };

  const [px, py] = project(plantLat, plantLon);
  const ptMap = new Map<string, [number, number]>();
  points.forEach((p) => ptMap.set(p.evidence_id, project(p.lat, p.lon)));

  // Detect points visually close to the registered plant so labels stack without collision
  const plantAnchorRight = px < W * 0.62;

  return (
    <div className="mt-1">
      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <span className="font-medium" style={{ color: 'var(--text-muted)' }}>
          Offline spatial plot (no external tiles)
        </span>
        <span className="font-mono" style={{ color: 'var(--text-dim)' }}>
          Plant {plantLat.toFixed(4)}, {plantLon.toFixed(4)}
        </span>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full rounded-lg border"
        style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border-subtle)' }}
        role="img"
        aria-label="Offline geospatial coordinate plot between plant and photo capture sites"
      >
        {/* Grid lines */}
        {[0.25, 0.5, 0.75].map((f) => (
          <g key={f}>
            <line
              x1={padX}
              y1={H * f}
              x2={W - padX}
              y2={H * f}
              stroke="var(--border-subtle)"
              strokeDasharray="2 3"
            />
            <line
              x1={W * f}
              y1={padY}
              x2={W * f}
              y2={H - padY}
              stroke="var(--border-subtle)"
              strokeDasharray="2 3"
            />
          </g>
        ))}

        {/* Legs (draw fail on top; stagger labels whenever midpoints sit close in screen space) */}
        {(() => {
          const placedMidpoints: Array<[number, number]> = [];
          const rank = (s: string) => (s === 'fail' ? 2 : s === 'warn' ? 1 : 0);
          const ordered = [...legs].sort((a, b) => rank(a.status) - rank(b.status));
          return ordered.map((leg, i) => {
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
            const collisions = placedMidpoints.filter(
              ([pmx, pmy]) => Math.hypot(pmx - mx, pmy - my) < 50
            ).length;
            placedMidpoints.push([mx, my]);
            const offsets = [-8, 16, -22, 30];
            const labelY = my + offsets[collisions % offsets.length];
            const displayKmh = leg.road_kmh ?? leg.kmh;
            const displayKm = leg.road_km ?? leg.km;
            return (
              <g key={i}>
                <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke={col} strokeWidth={2} strokeDasharray="5 3" />
                <text
                  x={mx}
                  y={labelY}
                  textAnchor="middle"
                  fontSize="9.5"
                  fontWeight="600"
                  fill={col}
                  stroke="var(--bg-card)"
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {displayKm} km road / {leg.minutes}m ({displayKmh} km/h)
                </text>
              </g>
            );
          });
        })()}

        {/* Plant marker */}
        <circle cx={px} cy={py} r={13} fill="var(--status-info-bg)" stroke="var(--accent)" strokeWidth={1.5} />
        <rect x={px - 4} y={py - 4} width={8} height={8} fill="var(--accent)" rx={1.5} />
        <text
          x={plantAnchorRight ? px + 14 : px - 14}
          y={py + 16}
          textAnchor={plantAnchorRight ? 'start' : 'end'}
          fontSize="10"
          fontWeight="700"
          fill="var(--accent)"
          stroke="var(--bg-card)"
          strokeWidth="3"
          paintOrder="stroke"
        >
          Registered Plant
        </text>

        {/* Evidence pins with smart edge-aware anchor flipping */}
        {points.map((pt, idx) => {
          const [ex, ey] = project(pt.lat, pt.lon);
          const distM = pt.distance_m ?? 0;
          const col =
            !pt.inside_polygon && distM > plantWarnM
              ? 'var(--status-fail)'
              : !pt.inside_polygon && distM > plantPassM
              ? 'var(--status-warn)'
              : 'var(--status-pass)';
          const nearRightEdge = ex > W * 0.62;
          const nearPlant = Math.hypot(ex - px, ey - py) < 28;
          const labelX = nearRightEdge ? ex - 10 : ex + 10;
          const labelY = nearPlant ? ey - 14 - (idx % 2) * 12 : ey - 8;
          const shortPlace = pt.nearest_place
            ? pt.nearest_place.split(',')[0].trim()
            : '';
          return (
            <g key={pt.evidence_id}>
              <circle cx={ex} cy={ey} r={5.5} fill={col} stroke="var(--bg-card)" strokeWidth={1.5} />
              <text
                x={labelX}
                y={labelY}
                textAnchor={nearRightEdge ? 'end' : 'start'}
                fontSize="10"
                fontWeight="600"
                fill="var(--text-primary)"
                stroke="var(--bg-card)"
                strokeWidth="3"
                paintOrder="stroke"
              >
                {pt.evidence_id}
                {shortPlace ? ` (${shortPlace})` : ''}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
