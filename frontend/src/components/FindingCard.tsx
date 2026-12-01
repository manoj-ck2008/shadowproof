import { Case, CheckResult } from '../types';
import { SunCurveChart } from './SunCurveChart';
import { AlertCircle, AlertTriangle, CheckCircle, Info } from 'lucide-react';
import { parseEvidenceWallClock } from '../utils/time';

interface FindingCardProps {
  result: CheckResult;
  caseMeta?: Case | null;
}

const PHYSICAL_RESULT_STYLES: Record<CheckResult['status'], { color: string; label: string }> = {
  fail: { color: '#F87171', label: 'Incompatible' },
  warn: { color: '#FBBF24', label: 'Review Needed' },
  info: { color: '#60A5FA', label: 'Unassessed' },
  pass: { color: '#34D399', label: 'Coexistent' },
};

export const FindingCard: React.FC<FindingCardProps> = ({ result, caseMeta }) => {
  const renderStatusPill = () => {
    switch (result.status) {
      case 'fail':
        return (
          <span className="status-pill fail">
            <AlertCircle size={14} /> Contradiction
          </span>
        );
      case 'warn':
        return (
          <span className="status-pill warn">
            <AlertTriangle size={14} /> Review Needed
          </span>
        );
      case 'pass':
        return (
          <span className="status-pill pass">
            <CheckCircle size={14} /> Consistent
          </span>
        );
      case 'info':
      default:
        return (
          <span className="status-pill info">
            <Info size={14} /> Informational
          </span>
        );
    }
  };

  const renderTagBadge = (tag?: string | null) => {
    if (!tag) return null;
    let bgColor = 'rgba(255, 255, 255, 0.08)';
    let color = '#94a3b8';

    if (tag.includes('Computed')) {
      bgColor = 'rgba(99, 102, 241, 0.15)';
      color = '#818cf8';
    } else if (tag.includes('AI reading')) {
      bgColor = 'rgba(168, 85, 247, 0.15)';
      color = '#c084fc';
    } else if (tag.includes('Heuristic')) {
      bgColor = 'rgba(236, 72, 153, 0.15)';
      color = '#f472b6';
    } else if (tag.includes('Sidecar')) {
      bgColor = 'rgba(20, 184, 166, 0.15)';
      color = '#2dd4bf';
    }

    return (
      <span className="badge-source" style={{ backgroundColor: bgColor, color: color }}>
        {tag}
      </span>
    );
  };

  // 4-step chain rendering for sun_scene
  const isSunScene = result.id === 'sun_scene' && result.data?.sun_curve;

  return (
    <div style={{
      backgroundColor: 'var(--bg-card)',
      border: result.status === 'fail' ? '1px solid var(--status-fail-border)' : '1px solid var(--border-subtle)',
      borderRadius: 'var(--radius-lg)',
      padding: '24px',
      marginBottom: '20px',
      boxShadow: 'var(--shadow-sm)',
    }}>
      {/* Top Header Row */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '12px' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
            {renderStatusPill()}
            {result.evidence_ids.length > 0 && (
              <span className="badge" style={{ backgroundColor: '#1e293b', color: '#cbd5e1' }}>
                Evidence: {result.evidence_ids.join(', ')}
              </span>
            )}
          </div>
          <h4 style={{ fontSize: '17px', fontWeight: 600, color: '#ffffff' }}>
            {result.title}
          </h4>
        </div>
      </div>

      {/* Summary */}
      <p style={{ fontSize: '14px', color: 'var(--text-muted)', marginBottom: '16px', lineHeight: 1.6 }}>
        {result.summary}
      </p>

      {/* 4-Step Chain for Sun Scene */}
      {isSunScene && (() => {
        const wall = parseEvidenceWallClock(result.data.capture_time);
        const locationLabel =
          result.data.used_plant_coords && caseMeta?.recycler
            ? caseMeta.recycler
            : result.data.lat != null && result.data.lon != null
              ? `${Number(result.data.lat).toFixed(4)}, ${Number(result.data.lon).toFixed(4)}${result.data.used_plant_coords ? ' (Plant)' : ' (EXIF)'}`
              : (caseMeta?.recycler || 'Facility Coordinates');
        const physResult = PHYSICAL_RESULT_STYLES[result.status] || PHYSICAL_RESULT_STYLES.info;

        return (
          <div style={{
            backgroundColor: 'rgba(255, 255, 255, 0.02)',
            border: '1px solid var(--border-subtle)',
            borderRadius: 'var(--radius-md)',
            padding: '16px',
            marginBottom: '16px',
          }}>
            <div style={{ fontSize: '13px', fontWeight: 600, color: '#93c5fd', marginBottom: '12px' }}>
              Physical Derivation Chain
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px', fontSize: '12px' }}>
              <div style={{ backgroundColor: '#1e293b', padding: '10px', borderRadius: 'var(--radius-sm)' }}>
                <div style={{ color: 'var(--text-dim)', marginBottom: '4px' }}>1. Photo Timestamp</div>
                <div style={{ fontWeight: 600 }}>{wall ? wall.displayFull : 'Recorded'}</div>
                <div style={{ color: 'var(--text-muted)', fontSize: '11px' }}>{locationLabel}</div>
              </div>
              <div style={{ backgroundColor: '#1e293b', padding: '10px', borderRadius: 'var(--radius-sm)' }}>
                <div style={{ color: 'var(--text-dim)', marginBottom: '4px' }}>2. Solar Position</div>
                <div style={{ fontWeight: 600 }}>{result.data.capture_elev}° elev</div>
                <div style={{ color: result.status === 'fail' ? '#f87171' : 'var(--text-muted)', fontSize: '11px' }}>
                  {result.data.sun_state_display}
                </div>
              </div>
              <div style={{ backgroundColor: '#1e293b', padding: '10px', borderRadius: 'var(--radius-sm)' }}>
                <div style={{ color: 'var(--text-dim)', marginBottom: '4px' }}>3. Scene Reading</div>
                <div style={{ fontWeight: 600, textTransform: 'capitalize' }}>{result.data.scene?.time_of_day}</div>
                <div style={{ color: 'var(--text-muted)', fontSize: '11px' }}>
                  {result.data.scene?.hard_shadows_visible ? 'Hard shadows' : 'Diffused lighting'}
                </div>
              </div>
              <div style={{ backgroundColor: '#1e293b', padding: '10px', borderRadius: 'var(--radius-sm)' }}>
                <div style={{ color: 'var(--text-dim)', marginBottom: '4px' }}>4. Physical Result</div>
                <div style={{ fontWeight: 600, color: physResult.color }}>
                  {physResult.label}
                </div>
                <div style={{ color: 'var(--text-muted)', fontSize: '11px' }}>Constraint rule</div>
              </div>
            </div>

            {/* SVG Sun Curve */}
            <SunCurveChart
              sunCurve={result.data.sun_curve}
              captureMinutes={result.data.capture_minutes}
              captureElev={result.data.capture_elev}
              captureTimeStr={wall ? wall.timeHHMM : 'Recorded'}
            />
          </div>
        );
      })()}

      {/* Numbered Derivation Steps */}
      <div style={{
        backgroundColor: 'rgba(0, 0, 0, 0.2)',
        borderRadius: 'var(--radius-md)',
        padding: '14px 18px',
      }}>
        <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-dim)', marginBottom: '10px' }}>
          Step-by-Step Derivation
        </div>
        <ol style={{ paddingLeft: '20px', margin: 0, display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {result.derivation.map((step, idx) => (
            <li key={idx} style={{ fontSize: '13px', color: 'var(--text-muted)', lineHeight: 1.5 }}>
              <span style={{ marginRight: '6px' }}>{renderTagBadge(step.tag)}</span>
              {step.text}
            </li>
          ))}
        </ol>
      </div>

      {/* Threshold note basis */}
      <div style={{ marginTop: '12px', fontSize: '11px', color: 'var(--text-dim)', fontStyle: 'italic' }}>
        Screening threshold, not a legal or forensic standard.
      </div>
    </div>
  );
};
