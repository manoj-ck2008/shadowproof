import React from 'react';
import { useAppStore } from '../store';
import { Shield, Sparkles, WifiOff, Database, AlertCircle } from 'lucide-react';

export const Header: React.FC = () => {
  const { health, resetToPicker, screen } = useAppStore();

  const renderAiBadge = () => {
    if (!health) return null;

    if (health.offline_mode || health.ai === 'offline') {
      return (
        <span className="badge" style={{ backgroundColor: 'rgba(148, 163, 184, 0.15)', color: '#94a3b8' }}>
          <WifiOff size={13} />
          Offline Mode
        </span>
      );
    }
    if (health.ai === 'no_key') {
      return (
        <span className="badge" style={{ backgroundColor: 'rgba(234, 179, 8, 0.15)', color: '#eab308' }}>
          <Database size={13} />
          AI Offline (Cache Only)
        </span>
      );
    }
    return (
      <span className="badge" style={{ backgroundColor: 'rgba(168, 85, 247, 0.15)', color: '#c084fc' }}>
        <Sparkles size={13} />
        Gemini 3.8 Flash
      </span>
    );
  };

  return (
    <header style={{
      backgroundColor: 'var(--bg-header)',
      borderBottom: '1px solid var(--border-subtle)',
      padding: '16px 24px',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      position: 'sticky',
      top: 0,
      zIndex: 10,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '14px', cursor: 'pointer' }} onClick={resetToPicker}>
        <div style={{
          backgroundColor: '#2563eb',
          color: '#ffffff',
          borderRadius: 'var(--radius-md)',
          padding: '8px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}>
          <Shield size={22} />
        </div>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ fontSize: '18px', fontWeight: 700, letterSpacing: '0.02em', color: '#ffffff' }}>
              SHADOWPROOF
            </span>
            <span className="badge" style={{ backgroundColor: '#1e293b', color: '#94a3b8' }}>v1.1</span>
          </div>
          <p style={{ fontSize: '12px', color: 'var(--text-muted)', margin: 0 }}>
            Forensic pre-audit engine for e-waste EPR claims
          </p>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
        {health && !health.demo_cache_complete && (
          <span className="badge" style={{ backgroundColor: 'rgba(239, 68, 68, 0.15)', color: '#f87171' }}>
            <AlertCircle size={13} />
            Demo cache incomplete
          </span>
        )}
        {renderAiBadge()}
        {screen !== 'picker' && (
          <button className="btn-secondary" onClick={resetToPicker} style={{ fontSize: '13px', padding: '6px 12px' }}>
            New Claim
          </button>
        )}
      </div>
    </header>
  );
};
