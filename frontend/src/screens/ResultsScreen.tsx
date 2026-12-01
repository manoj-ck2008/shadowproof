import React, { useRef, useState } from 'react';
import { useAppStore } from '../store';
import { EvidenceTimeline } from '../components/EvidenceTimeline';
import { FindingCard } from '../components/FindingCard';
import { AlertCircle, ChevronDown, ChevronUp, FileText, ArrowDown, Sparkles } from 'lucide-react';

export const ResultsScreen: React.FC = () => {
  const { report, results, activeCase, activeCaseId, evidence, streamState, setScreen, config } = useAppStore();
  const [showWeights, setShowWeights] = useState(false);
  const derivationRef = useRef<HTMLDivElement>(null);

  const scrollToDerivation = () => {
    derivationRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  // Derive material checks from live results if report is still streaming
  const failingCheckIds = Array.from(new Set(results.filter((r) => r.status === 'fail').map((r) => r.id)));
  const distinctCheckCount = new Set(results.map((r) => r.id)).size;
  const materialCount = report ? report.material_inconsistencies : failingCheckIds.length;
  const bandLabel = report ? report.band_label : (materialCount >= 2 ? 'Priority review' : (materialCount === 1 ? 'Review recommended' : 'Analyzing claim...'));

  // Group failing rows
  const failingResults = results.filter((r) => r.status === 'fail');

  // Compute triage score using screening weights from /api/config
  const weights: Record<string, number> = config?.weights || {};

  let triageScore = 0;
  failingCheckIds.forEach((id) => {
    triageScore += weights[id] || 0;
  });
  triageScore = Math.min(100, triageScore);

  return (
    <div style={{ maxWidth: '1000px', margin: '32px auto', padding: '0 20px' }}>
      {/* Streaming Status Banner */}
      {streamState === 'analyzing' && (
        <div style={{
          backgroundColor: 'rgba(59, 130, 246, 0.1)',
          border: '1px solid rgba(59, 130, 246, 0.3)',
          borderRadius: 'var(--radius-md)',
          padding: '12px 18px',
          marginBottom: '24px',
          display: 'flex',
          alignItems: 'center',
          gap: '12px',
          color: '#60a5fa',
        }}>
          <Sparkles size={18} className="animate-spin" />
          <span style={{ fontSize: '14px', fontWeight: 500 }}>
            Running forensic checks across physical, mathematical, and spatial constraints...
          </span>
        </div>
      )}

      {/* 1. Headline Band */}
      <div style={{
        backgroundColor: materialCount > 0 ? 'rgba(239, 68, 68, 0.08)' : 'rgba(16, 185, 129, 0.08)',
        border: materialCount > 0 ? '1px solid rgba(239, 68, 68, 0.3)' : '1px solid rgba(16, 185, 129, 0.3)',
        borderRadius: 'var(--radius-lg)',
        padding: '28px',
        marginBottom: '32px',
      }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '16px' }}>
          <div>
            <span className="badge" style={{
              backgroundColor: materialCount > 0 ? '#ef4444' : '#10b981',
              color: '#ffffff',
              fontSize: '12px',
              padding: '4px 10px',
              marginBottom: '8px',
            }}>
              {bandLabel}
            </span>
            <h2 style={{ fontSize: '28px', fontWeight: 700, color: '#ffffff', marginTop: '6px' }}>
              {materialCount > 0 ? `${materialCount} material inconsistencies` : 'No material inconsistency detected'}
            </h2>
            <p style={{ fontSize: '14px', color: 'var(--text-muted)', marginTop: '4px' }}>
              Claim: {activeCase?.name || activeCaseId} | Recycler: {activeCase?.recycler}
            </p>
          </div>

          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              className="btn-secondary"
              onClick={scrollToDerivation}
              style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px' }}
            >
              <ArrowDown size={15} />
              View derivation
            </button>
            {report && (
              <button
                className="btn-primary"
                onClick={() => setScreen('report')}
                style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px' }}
              >
                <FileText size={15} />
                Formal report
              </button>
            )}
          </div>
        </div>

        {/* Breakdown rows of failing checks */}
        {failingResults.length > 0 && (
          <div style={{
            marginTop: '20px',
            borderTop: '1px solid rgba(255, 255, 255, 0.08)',
            paddingTop: '16px',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
          }}>
            {failingResults.map((r, i) => (
              <div key={i} style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                fontSize: '14px',
                padding: '8px 12px',
                backgroundColor: 'rgba(0, 0, 0, 0.2)',
                borderRadius: 'var(--radius-sm)',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <AlertCircle size={16} style={{ color: '#ef4444' }} />
                  <span style={{ fontWeight: 600, color: '#ffffff' }}>{r.title}</span>
                </div>
                {r.evidence_ids.length > 0 && (
                  <span className="badge" style={{ backgroundColor: '#1e293b', color: '#94a3b8' }}>
                    {r.evidence_ids.join(', ')}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 2. Evidence Timeline */}
      {activeCaseId && (
        <EvidenceTimeline
          caseId={activeCaseId}
          evidence={evidence}
          results={results}
        />
      )}

      {/* 3. Finding Cards */}
      <div ref={derivationRef} style={{ marginBottom: '32px' }}>
        <h3 style={{ fontSize: '18px', fontWeight: 600, color: '#ffffff', marginBottom: '20px' }}>
          Detailed Finding Derivations ({distinctCheckCount} check families, {results.length} evaluations)
        </h3>
        {results.map((r, index) => (
          <FindingCard
            key={`${r.id}-${index}`}
            result={r}
            caseMeta={activeCase}
          />
        ))}
      </div>

      {/* 4. Collapsed "How the review priority score is computed" */}
      <div style={{
        backgroundColor: 'var(--bg-card)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-md)',
        overflow: 'hidden',
        marginBottom: '40px',
      }}>
        <button
          onClick={() => setShowWeights(!showWeights)}
          style={{
            width: '100%',
            padding: '16px 20px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '14px',
            color: 'var(--text-muted)',
            fontWeight: 500,
          }}
        >
          <span>How the review priority score is computed</span>
          {showWeights ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </button>

        {showWeights && (
          <div style={{ padding: '0 20px 20px 20px', fontSize: '13px', color: 'var(--text-muted)' }}>
            <p style={{ marginBottom: '12px' }}>
              <strong>Review priority score. A triage ordering aid, not a probability.</strong>
            </p>
            <p style={{ marginBottom: '16px', lineHeight: 1.5 }}>
              Calculated priority index: <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#ffffff' }}>{triageScore} / 100</span>.
              Weights reflect forensic screening priority across physical and document checks from <code style={{ color: '#93c5fd' }}>config/weights.yaml</code>:
            </p>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '10px' }}>
              {Object.entries(weights).map(([k, v]) => (
                <div key={k} style={{ backgroundColor: '#1e293b', padding: '8px 12px', borderRadius: 'var(--radius-sm)' }}>
                  <div style={{ fontSize: '11px', color: 'var(--text-dim)', textTransform: 'capitalize' }}>{k.replace('_', ' ')}</div>
                  <div style={{ fontSize: '14px', fontWeight: 600, color: '#ffffff' }}>+{v} pts</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
