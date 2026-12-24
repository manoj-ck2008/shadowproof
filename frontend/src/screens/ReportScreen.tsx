import React from 'react';
import {
  Archive,
  ArrowLeft,
  ExternalLink,
  FileDown,
  Printer,
  ShieldCheck,
} from 'lucide-react';
import { getBundleDownloadUrl, getPdfDownloadUrl } from '../api';
import { PILLARS } from '../components/FivePillarMatrix';
import { useAppStore } from '../store';

export const ReportScreen: React.FC = () => {
  const { report, activeCase, setScreen } = useAppStore();

  if (!report || !activeCase) {
    return (
      <div className="mx-auto max-w-4xl p-6 text-center text-sm" style={{ color: 'var(--text-muted)' }}>
        No active dossier selected. Run or load a case first.
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <button type="button" onClick={() => setScreen('results')} className="btn-secondary text-xs">
          <ArrowLeft size={14} /> Back to Findings
        </button>
        <div className="flex flex-wrap items-center gap-2">
          <a href={getPdfDownloadUrl(activeCase.id)} className="btn-secondary text-xs">
            <FileDown size={14} /> Download Vector PDF
          </a>
          <a href={getBundleDownloadUrl(activeCase.id)} className="btn-secondary text-xs">
            <Archive size={14} /> Download .spbundle.zip
          </a>
          <a
            href={`/verify/${report.report_hash}`}
            target="_blank"
            rel="noreferrer"
            className="btn-secondary text-xs"
          >
            <ExternalLink size={14} /> Public Verification Record
          </a>
          <button type="button" onClick={() => window.print()} className="btn-primary text-xs">
            <Printer size={14} /> Print Dossier
          </button>
        </div>
      </div>

      {/* Archival Dossier Body */}
      <article className="card space-y-6 p-6">
        <header className="border-b pb-4" style={{ borderColor: 'var(--border-subtle)' }}>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="font-mono text-xs uppercase tracking-wider" style={{ color: 'var(--accent)' }}>
                SHADOWPROOF Screening Dossier
              </div>
              <h1 className="mt-1 text-xl font-bold" style={{ color: 'var(--text-primary)' }}>
                {activeCase.name}
              </h1>
              <div className="mt-1 text-xs" style={{ color: 'var(--text-muted)' }}>
                Recycler: {activeCase.recycler} · Period: {activeCase.period} · Profile:{' '}
                {activeCase.profile_id || 'ewaste_cpcb_in'}
              </div>
            </div>
            <div className="text-right">
              <span
                className={`badge ${
                  report.band === 'HIGH'
                    ? 'badge-fail'
                    : report.band === 'REVIEW'
                    ? 'badge-warn'
                    : 'badge-pass'
                }`}
              >
                {report.band_label}
              </span>
              <div className="mt-1.5 font-mono text-xs" style={{ color: 'var(--text-muted)' }}>
                {report.material_inconsistencies}{' '}
                {report.material_inconsistencies === 1 ? 'material inconsistency' : 'material inconsistencies'} ·{' '}
                {report.warnings} {report.warnings === 1 ? 'warning' : 'warnings'}
              </div>
            </div>
          </div>
        </header>

        {/* Cryptographic Manifest Block */}
        <section
          className="rounded-lg border p-4 font-mono text-xs"
          style={{ backgroundColor: 'var(--bg-inset)', borderColor: 'var(--border-subtle)' }}
        >
          <div className="mb-2 flex items-center gap-2 font-sans text-xs font-bold" style={{ color: 'var(--accent)' }}>
            <ShieldCheck size={15} /> Cryptographic Integrity &amp; Reproducibility Envelope
          </div>
          <div className="space-y-1 break-all text-[11px]" style={{ color: 'var(--text-muted)' }}>
            <div>
              <strong style={{ color: 'var(--text-primary)' }}>Canonical Digest ({report.canon_version || 'jcs-rfc8785-v1'}):</strong>{' '}
              {report.report_hash}
            </div>
            {report.signature ? (
              <>
                <div>
                  <strong style={{ color: 'var(--text-primary)' }}>Operator Ed25519 Key Fingerprint:</strong>{' '}
                  {report.signature.key_fingerprint}
                </div>
                <div>
                  <strong style={{ color: 'var(--text-primary)' }}>Signature (base64):</strong>{' '}
                  {report.signature.value_b64}
                </div>
              </>
            ) : (
              <div>Ed25519 Signature: Unsigned in current session environment</div>
            )}
          </div>
        </section>

        {/* Summary by 5 Forensic Pillars */}
        <section className="space-y-4">
          <h2 className="text-sm font-bold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            Forensic Findings by Pillar
          </h2>
          {PILLARS.map((pillar) => {
            const pResults = report.results.filter((r) => r.question === pillar.key);
            if (pResults.length === 0) return null;
            return (
              <div key={pillar.key} className="space-y-2">
                <h3 className="text-xs font-bold" style={{ color: 'var(--text-primary)' }}>
                  Pillar {pillar.number}: {pillar.label}: {pillar.question}
                </h3>
                <div className="overflow-x-auto rounded border" style={{ borderColor: 'var(--border-subtle)' }}>
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr style={{ backgroundColor: 'var(--bg-inset)', color: 'var(--text-muted)' }}>
                        <th className="p-2.5 font-mono">Check</th>
                        <th className="p-2.5">Status</th>
                        <th className="p-2.5">Evidence</th>
                        <th className="p-2.5">Observation</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pResults.map((r, i) => (
                        <tr key={i} className="border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                          <td className="p-2.5 font-mono text-[11px]">{r.id}</td>
                          <td className="p-2.5">
                            <span className={`badge badge-${r.status}`}>{r.status}</span>
                          </td>
                          <td className="p-2.5 font-mono text-[11px]">
                            {r.evidence_ids.length > 0 ? r.evidence_ids.join(', ') : 'Case'}
                          </td>
                          <td className="p-2.5" style={{ color: 'var(--text-muted)' }}>
                            <div className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                              {r.title}
                            </div>
                            <div>{r.summary}</div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })}
        </section>

        <footer className="border-t pt-4 text-[11px]" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-dim)' }}>
          Note: Automated checks report physical and documentary consistency screening observations only; every material inconsistency requires human auditor corroboration and does not by itself establish intent.
        </footer>
      </article>
    </div>
  );
};
