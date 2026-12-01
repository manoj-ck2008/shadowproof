import React from 'react';
import { useAppStore } from '../store';

export const Footer: React.FC = () => {
  const { config } = useAppStore();

  return (
    <footer
      className="no-print border-t py-4 text-xs"
      style={{
        borderColor: 'var(--border-subtle)',
        backgroundColor: 'var(--bg-header)',
        color: 'var(--text-muted)',
      }}
    >
      <div className="mx-auto flex max-w-[1440px] flex-col items-start justify-between gap-2 px-4 sm:flex-row sm:items-center">
        <div>
          {config?.screening_note ||
            'Physical & documentary consistency screening tool. Observations require human auditor corroboration.'}
        </div>
        <div className="flex items-center gap-3 font-mono text-[11px]">
          <span>MIT License</span>
          <span>·</span>
          <span>RFC 8785 (JCS) + Ed25519</span>
          <span>·</span>
          <span>v{config?.version || '2.0.0'}</span>
        </div>
      </div>
    </footer>
  );
};
