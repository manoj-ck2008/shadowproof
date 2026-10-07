import React from 'react';
import { CheckResult, Evidence } from '../types';
import { Clock, Image as ImageIcon, FileText } from 'lucide-react';
import { getThumbnailUrl } from '../api';

interface TimelineProps {
  caseId: string;
  evidence: Evidence[];
  results: CheckResult[];
}

interface TimelineEvent {
  id: string;
  kind: 'photo' | 'slip';
  timestamp: Date | null;
  displayTime: string;
  tzAssumed?: boolean;
  isFailing: boolean;
  failCheckTitle?: string;
  filename: string;
}

export const EvidenceTimeline: React.FC<TimelineProps> = ({ caseId, evidence, results }) => {
  if (evidence.length === 0) return null;

  // Find failing evidence IDs and corresponding titles
  const failingMap = new Map<string, string>();
  results
    .filter((r) => r.status === 'fail')
    .forEach((r) => {
      r.evidence_ids.forEach((evId) => {
        if (!failingMap.has(evId)) {
          failingMap.set(evId, r.title);
        }
      });
    });

  // Extract events
  const events: TimelineEvent[] = [];

  evidence.forEach((ev) => {
    if (ev.kind === 'photo') {
      const dtStr = ev.exif?.taken_local;
      const dt = dtStr ? new Date(dtStr) : null;
      events.push({
        id: ev.id,
        kind: 'photo',
        timestamp: dt,
        displayTime: dt ? dt.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : 'No timestamp',
        tzAssumed: ev.exif?.tz_assumed,
        isFailing: failingMap.has(ev.id),
        failCheckTitle: failingMap.get(ev.id),
        filename: ev.filename,
      });
    } else {
      // Slip: date + time if present
      const slipDate = ev.slip?.date;
      const slipTime = ev.slip?.time || '00:00';
      let dt: Date | null = null;
      if (slipDate) {
        dt = new Date(`${slipDate}T${slipTime}:00`);
      }
      events.push({
        id: ev.id,
        kind: 'slip',
        timestamp: dt,
        displayTime: ev.slip?.time ? `${slipDate} ${ev.slip.time}` : (slipDate || 'No date'),
        tzAssumed: false,
        isFailing: failingMap.has(ev.id),
        failCheckTitle: failingMap.get(ev.id),
        filename: ev.filename,
      });
    }
  });

  // Sort by timestamp if available
  events.sort((a, b) => {
    if (!a.timestamp) return 1;
    if (!b.timestamp) return -1;
    return a.timestamp.getTime() - b.timestamp.getTime();
  });

  // Helper to compute neutral gap between events
  const formatGap = (t1: Date | null, t2: Date | null) => {
    if (!t1 || !t2) return null;
    const diffMs = t2.getTime() - t1.getTime();
    if (diffMs <= 0) return null;
    const totalMin = Math.round(diffMs / 60000);
    const hours = Math.floor(totalMin / 60);
    const mins = totalMin % 60;
    if (hours > 0) {
      return `+${hours} h ${String(mins).padStart(2, '0')} min`;
    }
    return `+${mins} min`;
  };

  return (
    <div style={{
      backgroundColor: 'var(--bg-card)',
      border: '1px solid var(--border-subtle)',
      borderRadius: 'var(--radius-lg)',
      padding: '24px',
      marginBottom: '32px',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '18px' }}>
        <Clock size={18} style={{ color: '#60a5fa' }} />
        <h3 style={{ fontSize: '16px', fontWeight: 600, color: '#ffffff' }}>Evidence Chronology</h3>
      </div>

      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        overflowX: 'auto',
        paddingBottom: '8px',
      }}>
        {events.map((evt, idx) => {
          const nextEvt = events[idx + 1];
          const gapText = nextEvt ? formatGap(evt.timestamp, nextEvt.timestamp) : null;

          return (
            <React.Fragment key={evt.id}>
              {/* Event Card */}
              <div
                title={evt.isFailing ? evt.failCheckTitle : undefined}
                style={{
                  flexShrink: 0,
                  width: '160px',
                  backgroundColor: evt.isFailing ? 'rgba(239, 68, 68, 0.08)' : 'rgba(255, 255, 255, 0.02)',
                  border: evt.isFailing ? '1.5px solid #ef4444' : '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-md)',
                  padding: '12px',
                  position: 'relative',
                  cursor: evt.isFailing ? 'help' : 'default',
                }}
              >
                {/* Thumbnail */}
                <div style={{
                  width: '100%',
                  height: '90px',
                  backgroundColor: '#0a0e17',
                  borderRadius: 'var(--radius-sm)',
                  marginBottom: '10px',
                  overflow: 'hidden',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}>
                  <img
                    src={getThumbnailUrl(caseId, evt.id)}
                    alt={evt.id}
                    style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                    onError={(e) => {
                      // Fallback icon
                      (e.target as HTMLElement).style.display = 'none';
                    }}
                  />
                  {evt.kind === 'slip' ? (
                    <FileText size={24} style={{ color: 'var(--text-dim)' }} />
                  ) : (
                    <ImageIcon size={24} style={{ color: 'var(--text-dim)' }} />
                  )}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '4px' }}>
                  <span style={{ fontWeight: 700, fontSize: '13px', color: evt.isFailing ? '#f87171' : '#ffffff' }}>
                    {evt.id}
                  </span>
                  <span className="badge" style={{
                    fontSize: '10px',
                    backgroundColor: evt.kind === 'photo' ? 'rgba(59, 130, 246, 0.15)' : 'rgba(20, 184, 166, 0.15)',
                    color: evt.kind === 'photo' ? '#60a5fa' : '#2dd4bf',
                  }}>
                    {evt.kind}
                  </span>
                </div>

                <div style={{ fontSize: '11px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  {evt.displayTime}
                </div>
                {evt.tzAssumed && (
                  <div style={{ fontSize: '10px', color: 'var(--text-dim)' }}>time zone assumed</div>
                )}
                {evt.isFailing && (
                  <div style={{ fontSize: '10px', color: '#ef4444', fontWeight: 600, marginTop: '4px' }}>
                    Contradiction
                  </div>
                )}
              </div>

              {/* Neutral Gap Connector */}
              {gapText && (
                <div style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  flexShrink: 0,
                  padding: '0 4px',
                }}>
                  <span style={{ fontSize: '10px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '2px' }}>
                    {gapText}
                  </span>
                  <div style={{ width: '32px', height: '1px', backgroundColor: '#334155' }} />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};
