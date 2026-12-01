import React, { useEffect, useRef, useState } from 'react';
import { Map as MapLibreMap } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { Globe2, Radar } from 'lucide-react';
import { OfflineTacticalRadar } from './OfflineTacticalRadar';

interface RouteMapProps {
  plantLat: number;
  plantLon: number;
  points: any[];
  legs: any[];
  offlineMode?: boolean;
}

export const RouteMap: React.FC<RouteMapProps> = ({
  plantLat,
  plantLon,
  points,
  legs,
}) => {
  const [viewMode, setViewMode] = useState<'radar' | 'maplibre'>('radar');
  const [mapError, setMapError] = useState<string | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (viewMode !== 'maplibre' || !mapContainerRef.current) return;
    let map: MapLibreMap | null = null;
    try {
      const features: any[] = [
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [plantLon, plantLat] },
          properties: { label: 'Plant', kind: 'plant' },
        },
        ...points.map((pt) => ({
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [pt.lon, pt.lat] },
          properties: { label: pt.evidence_id, kind: 'evidence' },
        })),
      ];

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
            {
              id: 'bg',
              type: 'background',
              paint: { 'background-color': '#0b111e' },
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
              paint: { 'circle-radius': 6, 'circle-color': '#34d399' },
            },
          ],
        },
        center: [plantLon, plantLat],
        zoom: 7,
      });
      map.on('error', () => setMapError('WebGL/MapLibre renderer unavailable; displaying Offline Spatial Radar.'));
    } catch {
      setMapError('WebGL unavailable; displaying Offline Spatial Radar.');
    }

    return () => {
      if (map) map.remove();
    };
  }, [viewMode, plantLat, plantLon, points]);

  return (
    <div
      className="mt-3 rounded-lg border p-3"
      style={{
        backgroundColor: 'var(--bg-inset)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
          Geospatial &amp; Transit Telemetry ({points.length} geotags · {legs.length} legs)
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
              className="flex items-center justify-between rounded border px-2.5 py-1.5 font-mono text-[11px]"
              style={{
                backgroundColor: 'var(--bg-card)',
                borderColor: 'var(--border-subtle)',
                color: 'var(--text-muted)',
              }}
            >
              <span>
                {leg.from} → {leg.to}
              </span>
              <span>
                {leg.km} km ({leg.road_km ?? leg.km} km road) · {leg.kmh} km/h
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
