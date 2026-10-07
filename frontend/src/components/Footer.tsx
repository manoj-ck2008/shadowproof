import React from 'react';

export const Footer: React.FC = () => {
  return (
    <footer style={{
      borderTop: '1px solid var(--border-subtle)',
      padding: '24px',
      marginTop: '60px',
      fontSize: '12px',
      color: 'var(--text-dim)',
      backgroundColor: 'var(--bg-header)',
    }}>
      <div style={{ maxWidth: '1100px', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
        <p>
          <strong style={{ color: 'var(--text-muted)' }}>Privacy Notice:</strong> Synthetic demo data. Do not upload real evidence to the free-tier AI.
        </p>
        <p>
          <strong style={{ color: 'var(--text-muted)' }}>Honest Limit:</strong> Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence, not sophisticated post-processing. The stronger v2 standard is cryptographically signed capture at source.
        </p>
        <p style={{ marginTop: '8px' }}>
          SHADOWPROOF v1.1. Forensic pre-audit screening tool for e-waste EPR claims. Inspired by allegations reported by Reuters.
        </p>
      </div>
    </footer>
  );
};
