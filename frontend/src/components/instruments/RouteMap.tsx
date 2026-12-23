import React, { useEffect, useRef, useState } from 'react';
import { Globe2, Radar } from 'lucide-react';
import { OfflineTacticalRadar } from './OfflineTacticalRadar';

interface RouteMapProps {
  plantLat: number;
  plantLon: number;
  points: any[];
  legs: any[];
  offlineMode?: boolean;
  plantPassM?: number;
  plantWarnM?: number;
  plantPolygonGeojson?: Record<string, any> | null;
}

export const RouteMap: React.FC<RouteMapProps> = ({
  plantLat,
  plantLon,
  points,
  legs,
  plantPassM = 150,
  plantWarnM = 500,
  plantPolygonGeojson = null,
}) => {
  const [viewMode, setViewMode] = useState<'radar' | 'maplibre'>('radar');
  const [mapError, setMapError] = useState<string | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (viewMode !== 'maplibre' || !mapContainerRef.current) return;
    let map: any = null;
    let cancelled = false;

    const mountMap = async () => {
      try {
        // Dynamically import maplibre-gl and its worker so the main bundle stays lean and works offline.
        const [{ Map: MapLibreMap, LngLatBounds, setWorkerUrl }, workerMod] = await Promise.all([
          import('maplibre-gl'),
          import('maplibre-gl/dist/maplibre-gl-worker.mjs?url'),
          import('maplibre-gl/dist/maplibre-gl.css'),
        ]);
        if (cancelled || !mapContainerRef.current) return;
        if (workerMod?.default) {
          setWorkerUrl(workerMod.default);
        }

        const isLight = document.documentElement.getAttribute('data-theme') === 'light';
        const bgCol = isLight ? '#f8fafc' : '#0b111e';

        const features: any[] = [
          {
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [plantLon, plantLat] },
            properties: { label: 'Plant', kind: 'plant' },
          },
          ...points.map((pt) => {
            const distM = Number(pt.distance_m ?? 0);
            const status = !pt.inside_polygon && distM > plantWarnM
              ? 'fail'
              : !pt.inside_polygon && distM > plantPassM
              ? 'warn'
              : 'pass';
            return {
              type: 'Feature',
              geometry: { type: 'Point', coordinates: [pt.lon, pt.lat] },
              properties: { label: pt.evidence_id, kind: 'evidence', status },
            };
          }),
        ];

        if (plantPolygonGeojson) {
          const geom = plantPolygonGeojson.geometry || plantPolygonGeojson;
          if (geom?.type && geom?.coordinates) {
            features.push({
              type: 'Feature',
              geometry: geom,
              properties: { kind: 'geofence' },
            });
          }
        }

        if (points.length >= 2) {
          features.push({
            type: 'Feature',
            geometry: {
              type: 'LineString',
              coordinates: points.map((pt) => [pt.lon, pt.lat]),
            },
            properties: { kind: 'route' },
          });
        }

        map = new MapLibreMap({
          container: mapContainerRef.current,
          style: {
            version: 8,
            sources: {
              audit: {
                type: 'geojson',
                data: { type: 'FeatureCollection', features },
              },
            },
            layers: [
              { id: 'bg', type: 'background', paint: { 'background-color': bgCol } },
              {
                id: 'geofence-fill',
                type: 'fill',
                source: 'audit',
                filter: ['==', ['get', 'kind'], 'geofence'],
                paint: { 'fill-color': '#2563eb', 'fill-opacity': 0.14 },
              },
              {
                id: 'geofence-line',
                type: 'line',
                source: 'audit',
                filter: ['==', ['get', 'kind'], 'geofence'],
                paint: { 'line-color': '#60a5fa', 'line-width': 1.5 },
              },
              {
                id: 'route-line',
                type: 'line',
                source: 'audit',
                filter: ['==', ['get', 'kind'], 'route'],
                paint: { 'line-color': '#f87171', 'line-width': 2.5, 'line-dasharray': [2, 2] },
              },
              {
                id: 'plant-dot',
                type: 'circle',
                source: 'audit',
                filter: ['==', ['get', 'kind'], 'plant'],
                paint: { 'circle-radius': 8, 'circle-color': '#60a5fa' },
              },
              {
                id: 'evidence-dot',
                type: 'circle',
                source: 'audit',
                filter: ['==', ['get', 'kind'], 'evidence'],
                paint: {
                  'circle-radius': 6,
                  'circle-color': [
                    'match',
                    ['get', 'status'],
                    'fail', '#f87171',
                    'warn', '#fbbf24',
                    '#34d399',
                  ],
                },
              },
            ],
          },
          center: [plantLon, plantLat],
          zoom: 7,
        });

        const bounds = new LngLatBounds([plantLon, plantLat], [plantLon, plantLat]);
        points.forEach((pt) => bounds.extend([pt.lon, pt.lat]));
        if (points.length >= 1) {
          map.fitBounds(bounds, { padding: 48, maxZoom: 15, duration: 0 });
        }
        map.on('error', () => {
          if (!cancelled) {
            setMapError('WebGL/MapLibre renderer unavailable; displaying Offline Spatial Radar.');
          }
        });
      } catch {
        if (!cancelled) {
          setMapError('WebGL unavailable; displaying Offline Spatial Radar.');
        }
      }
    };

    void mountMap();

    return () => {
      cancelled = true;
      if (map) map.remove();
    };
  }, [viewMode, plantLat, plantLon, points, plantPassM, plantWarnM, plantPolygonGeojson]);

  return (
    <div
      className="mt-3 rounded-lg p-3"
      style={{
        backgroundColor: 'var(--bg-inset)',
      }}
    >
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
          Geospatial &amp; transit ({points.length} {points.length === 1 ? 'geotag' : 'geotags'} · {legs.length} {legs.length === 1 ? 'leg' : 'legs'})
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setMapError(null);
              setViewMode('radar');
            }}
            className={viewMode === 'radar' ? 'btn-primary text-[11px]' : 'btn-secondary text-[11px]'}
            style={{ padding: '4px 8px' }}
          >
            <Radar size={12} /> Offline Radar
          </button>
          <button
            type="button"
            onClick={() => setViewMode('maplibre')}
            className={viewMode === 'maplibre' ? 'btn-primary text-[11px]' : 'btn-secondary text-[11px]'}
            style={{ padding: '4px 8px' }}
            title="Self-contained MapLibre vector GeoJSON canvas (no external tile requests)"
          >
            <Globe2 size={12} /> MapLibre GeoJSON
          </button>
        </div>
      </div>

      {viewMode === 'maplibre' && !mapError ? (
        <div
          ref={mapContainerRef}
          className="h-56 w-full rounded border"
          style={{ borderColor: 'var(--border-subtle)' }}
        />
      ) : (
        <OfflineTacticalRadar
          plantLat={plantLat}
          plantLon={plantLon}
          points={points}
          legs={legs}
          plantPassM={plantPassM}
          plantWarnM={plantWarnM}
        />
      )}

      {mapError && (
        <div className="mt-1.5 text-[11px]" style={{ color: 'var(--text-muted)' }}>
          {mapError}
        </div>
      )}

      {legs.length > 0 && (
        <div className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
          {legs.map((leg, i) => (
            <div
              key={i}
              className="flex items-center justify-between gap-2 rounded px-2.5 py-1.5 font-mono text-[11px]"
              style={{
                backgroundColor: 'var(--bg-card)',
                color: 'var(--text-muted)',
              }}
            >
              <span className="shrink-0 whitespace-nowrap font-semibold" style={{ color: 'var(--text-primary)' }}>
                {leg.from} → {leg.to}
              </span>
              <span className="truncate whitespace-nowrap">
                {leg.road_km ?? leg.km} km road · {leg.road_kmh ?? leg.kmh} km/h
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
