import React from 'react';
import { useAppStore } from '../store';
import { Printer, ArrowLeft, Download } from 'lucide-react';
import { getThumbnailUrl } from '../api';

export const ReportScreen: React.FC = () => {
  const { report, setScreen } = useAppStore();

  if (!report) {
    return (
      <div style={{ maxWidth: '800px', margin: '60px auto', textAlign: 'center' }}>
        <p>No report loaded.</p>
        <button className="btn-secondary" onClick={() => setScreen('picker')} style={{ marginTop: '16px' }}>
          Back to Claim Selection
        </button>
      </div>
    );
  }

  const { case: claimCase, results, evidence, report_hash, generated_at, band_label, material_inconsistencies } = report;

  // Group findings: fail, then warn, then pass/info
  const sortedFindings = [...results].sort((a, b) => {
    const score = (status: string) => (status === 'fail' ? 3 : (status === 'warn' ? 2 : 1));
    return score(b.status) - score(a.status);
  });

  return (
    <div style={{ maxWidth: '900px', margin: '30px auto', padding: '0 20px' }}>
      {/* Action Bar (hidden when printing) */}
      <div className="no-print" style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        marginBottom: '24px',
      }}>
        <button
          className="btn-secondary"
          onClick={() => setScreen('results')}
          style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
        >
          <ArrowLeft size={16} /> Back to Results
        </button>

        <div style={{ display: 'flex', gap: '12px' }}>
          <a
            href={`/api/cases/${claimCase.id}/report.pdf`}
            download={`SHADOWPROOF-${claimCase.id}.pdf`}
            className="btn-secondary"
            style={{ display: 'flex', alignItems: 'center', gap: '8px', textDecoration: 'none' }}
          >
            <Download size={16} /> Download PDF
          </a>
          <button
            className="btn-primary"
            onClick={() => window.print()}
            style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
          >
            <Printer size={16} /> Print Document
          </button>
        </div>
      </div>

      {/* Formal Printable Document Card */}
      <div className="card" style={{
        backgroundColor: '#ffffff',
        color: '#0f172a',
        padding: '48px',
        borderRadius: 'var(--radius-lg)',
        boxShadow: 'var(--shadow-lg)',
      }}>
        {/* Document Header */}
        <div style={{ borderBottom: '2px solid #0f172a', paddingBottom: '20px', marginBottom: '28px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <div style={{ fontSize: '12px', fontWeight: 700, letterSpacing: '0.08em', color: '#64748b', textTransform: 'uppercase' }}>
                Forensic Pre-Audit Report
              </div>
              <h1 style={{ fontSize: '26px', fontWeight: 800, color: '#0f172a', marginTop: '4px' }}>
                SHADOWPROOF EPR CLAIM AUDIT
              </h1>
              <p style={{ fontSize: '13px', color: '#475569', marginTop: '2px' }}>
                Automated physical, document, spatial-temporal and image reuse pre-audit
              </p>
            </div>

            {/* Offline QR Code and Verification Badge */}
            <div style={{ textAlign: 'center' }}>
              <img
                src={`/api/qr/${report_hash}`}
                alt="Verification QR Code"
                style={{ width: '84px', height: '84px', border: '1px solid #e2e8f0', borderRadius: '4px' }}
              />
              <div style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)', marginTop: '4px' }}>
                Scan to Verify
              </div>
            </div>
          </div>
        </div>

        {/* Claim Particulars */}
        <div style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '12px',
          backgroundColor: '#f8fafc',
          border: '1px solid #e2e8f0',
          borderRadius: 'var(--radius-md)',
          padding: '16px',
          fontSize: '13px',
          marginBottom: '28px',
        }}>
          <div><strong>Claim ID:</strong> {claimCase.id}</div>
          <div><strong>Period:</strong> {claimCase.period}</div>
          <div><strong>Recycler:</strong> {claimCase.recycler}</div>
          <div><strong>Bundle Volume:</strong> {claimCase.claimed_bundle_t.toFixed(1)} t</div>
          <div><strong>Plant Coordinates:</strong> {claimCase.plant_lat.toFixed(4)}, {claimCase.plant_lon.toFixed(4)}</div>
          <div><strong>Monthly Capacity:</strong> {claimCase.capacity_t_per_month.toFixed(0)} t ({claimCase.claimed_monthly_t.toFixed(0)} t claimed)</div>
          <div><strong>Report Generated:</strong> {new Date(generated_at).toLocaleString('en-GB')}</div>
          <div><strong>Integrity Hash:</strong> <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px' }}>{report_hash.slice(0, 16)}...</span></div>
        </div>

        {/* Executive Findings Summary */}
        <div style={{
          backgroundColor: material_inconsistencies > 0 ? '#fef2f2' : '#f0fdf4',
          border: material_inconsistencies > 0 ? '1.5px solid #f87171' : '1.5px solid #86efac',
          borderRadius: 'var(--radius-md)',
          padding: '20px',
          marginBottom: '32px',
        }}>
          <div style={{ fontSize: '12px', fontWeight: 700, textTransform: 'uppercase', color: material_inconsistencies > 0 ? '#b91c1c' : '#15803d' }}>
            Audit Screening Outcome
          </div>
          <div style={{ fontSize: '20px', fontWeight: 800, color: '#0f172a', marginTop: '4px' }}>
            {band_label} ({material_inconsistencies} material {material_inconsistencies === 1 ? 'inconsistency' : 'inconsistencies'} found)
          </div>
          <p style={{ fontSize: '13px', color: '#475569', marginTop: '6px', lineHeight: 1.5 }}>
            Screening output highlights contradictions derived directly from physical solar constraints, document arithmetic, and image hashes.
          </p>
        </div>

        {/* Detailed Findings List */}
        <h2 style={{ fontSize: '18px', fontWeight: 700, marginBottom: '16px', borderBottom: '1px solid #e2e8f0', paddingBottom: '8px' }}>
          Finding Derivations
        </h2>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px', marginBottom: '36px' }}>
          {sortedFindings.map((f, i) => (
            <div
              key={i}
              style={{
                border: '1px solid #e2e8f0',
                borderRadius: 'var(--radius-md)',
                padding: '16px',
                backgroundColor: f.status === 'fail' ? '#fffbfa' : '#ffffff',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span style={{
                    fontSize: '11px',
                    fontWeight: 700,
                    textTransform: 'uppercase',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    backgroundColor: f.status === 'fail' ? '#fee2e2' : (f.status === 'warn' ? '#fef3c7' : '#dcfce7'),
                    color: f.status === 'fail' ? '#b91c1c' : (f.status === 'warn' ? '#b45309' : '#15803d'),
                  }}>
                    {f.status.toUpperCase()}
                  </span>
                  <span style={{ fontWeight: 700, fontSize: '15px' }}>{f.title}</span>
                </div>
                {f.evidence_ids.length > 0 && (
                  <span style={{ fontSize: '12px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                    [{f.evidence_ids.join(', ')}]
                  </span>
                )}
              </div>

              <p style={{ fontSize: '13px', color: '#334155', marginBottom: '12px', lineHeight: 1.5 }}>
                {f.summary}
              </p>

              <div style={{ backgroundColor: '#f8fafc', padding: '10px 14px', borderRadius: '4px', fontSize: '12px' }}>
                <div style={{ fontWeight: 600, color: '#64748b', marginBottom: '6px' }}>Derivation Steps:</div>
                <ol style={{ paddingLeft: '18px', margin: 0, display: 'flex', flexDirection: 'column', gap: '4px' }}>
                  {f.derivation.map((s, si) => (
                    <li key={si} style={{ color: '#475569' }}>
                      <strong style={{ color: '#0f172a', marginRight: '4px' }}>{s.tag || `[${s.kind}]`}</strong>
                      {s.text}
                    </li>
                  ))}
                </ol>
              </div>

              <div style={{ marginTop: '8px', fontSize: '11px', color: '#94a3b8', fontStyle: 'italic' }}>
                Screening threshold, not a legal or forensic standard.
              </div>
            </div>
          ))}
        </div>

        {/* Evidence Appendix */}
        <h2 style={{ fontSize: '18px', fontWeight: 700, marginBottom: '14px', borderBottom: '1px solid #e2e8f0', paddingBottom: '8px' }}>
          Evidence Index
        </h2>
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(5, 1fr)',
          gap: '12px',
          marginBottom: '36px',
        }}>
          {evidence.map((ev) => (
            <div key={ev.id} style={{ border: '1px solid #e2e8f0', borderRadius: '4px', padding: '8px', textAlign: 'center' }}>
              <img
                src={getThumbnailUrl(claimCase.id, ev.id)}
                alt={ev.id}
                style={{ width: '100%', height: '70px', objectFit: 'cover', borderRadius: '2px', marginBottom: '6px' }}
                onError={(e) => { (e.target as HTMLElement).style.display = 'none'; }}
              />
              <div style={{ fontWeight: 700, fontSize: '12px' }}>{ev.id}</div>
              <div style={{ fontSize: '10px', color: '#64748b' }}>{ev.kind}</div>
              <div style={{ fontSize: '9px', fontFamily: 'var(--font-mono)', color: '#94a3b8', marginTop: '2px' }}>
                {ev.sha256.slice(0, 8)}...
              </div>
            </div>
          ))}
        </div>

        {/* Verification & Limitations Footer */}
        <div style={{
          borderTop: '2px solid #e2e8f0',
          paddingTop: '20px',
          fontSize: '11px',
          color: '#64748b',
          lineHeight: 1.6,
        }}>
          <p>
            <strong>Report Verification:</strong> Visit <span style={{ fontFamily: 'var(--font-mono)' }}>/verify/{report_hash}</span> to confirm integrity. The SHA-256 hash was generated canonically from this report structure.
          </p>
          <p style={{ marginTop: '6px' }}>
            <strong>Limits & Disclaimers:</strong> This report verifies nothing about the authenticity of any certificate. Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence, not sophisticated post-processing. The stronger v2 standard is cryptographically signed capture at source.
          </p>
        </div>
      </div>
    </div>
  );
};
