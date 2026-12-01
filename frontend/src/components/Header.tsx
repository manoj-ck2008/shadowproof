import React from 'react';
import {
  ArrowLeft,
  Camera,
  Compass,
  FileCheck2,
  ShieldCheck,
  WifiOff,
} from 'lucide-react';
import { useAppStore } from '../store';
import { ThemeToggle } from './ThemeToggle';

export const Header: React.FC = () => {
  const {
    screen,
    health,
    activeCase,
    config,
    setScreen,
    resetToPicker,
    setTourOpen,
  } = useAppStore();

  const activeProfile = config?.profiles?.find(
    (p) => p.profile_id === (activeCase?.profile_id || 'ewaste_cpcb_in')
  );

  const aiChip = () => {
    if (!health) {
      return (
        <span className="badge badge-info" title="Checking system readiness">
          AI: checking
        </span>
      );
    }
    if (health.offline_mode || health.ai === 'offline') {
      return (
        <span className="badge badge-info" title="Air-gapped deterministic + cached execution">
          <WifiOff size={12} /> Offline Air-Gapped
        </span>
      );
    }
    if (health.ai === 'ready') {
      const label = health.provider && health.provider !== 'auto'
        ? `${health.provider} · ${health.model}`
        : health.model;
      return (
        <span className="badge badge-pass" title={`Active Observer: ${label}`}>
          AI: {label}
        </span>
      );
    }
    return (
      <span className="badge badge-warn" title="No cloud key; deterministic + heuristic cache active">
        Local Heuristic + Cache
      </span>
    );
  };

  return (
    <header
      className="no-print sticky top-0 z-30 border-b"
      style={{
        backgroundColor: 'var(--bg-header)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div
        className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3"
      >
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={resetToPicker}
            className="flex items-center gap-2.5 text-left transition-opacity hover:opacity-85"
            aria-label="SHADOWPROOF home"
          >
            <div
              className="flex h-9 w-9 items-center justify-center rounded-lg border"
              style={{
                backgroundColor: 'var(--accent-solid)',
                borderColor: 'var(--accent)',
                color: '#FFFFFF',
              }}
            >
              <ShieldCheck size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                  SHADOWPROOF
                </span>
                <span className="badge badge-source font-mono text-[10px]">
                  v{config?.version || '2.0.0'}
                </span>
              </div>
              <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>
                Don&apos;t trust the certificate. Check the shadow.
              </div>
            </div>
          </button>

          {activeCase && screen !== 'picker' && (
            <div
              className="hidden items-center gap-2 border-l pl-3 md:flex"
              style={{ borderColor: 'var(--border-subtle)' }}
            >
              <span className="text-xs font-medium" style={{ color: 'var(--text-primary)' }}>
                {activeCase.recycler}
              </span>
              <span className="badge badge-info">
                {activeProfile?.display_name || activeCase.profile_id || 'India CPCB E-Waste'}
              </span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {aiChip()}

          <button
            type="button"
            onClick={() => setTourOpen(true)}
            className="btn-secondary"
            style={{ padding: '6px 10px', fontSize: '12px' }}
          >
            <Compass size={14} /> Guided Tour
          </button>

          <button
            type="button"
            onClick={() => setScreen(screen === 'capture' ? 'picker' : 'capture')}
            className="btn-secondary"
            style={{ padding: '6px 10px', fontSize: '12px' }}
          >
            <Camera size={14} /> {screen === 'capture' ? 'Exit Capture' : 'Capture PWA'}
          </button>

          {screen === 'results' && activeCase && (
            <button
              type="button"
              onClick={() => setScreen('report')}
              className="btn-primary"
              style={{ padding: '6px 12px', fontSize: '12px' }}
            >
              <FileCheck2 size={14} /> Audit Dossier
            </button>
          )}

          {screen !== 'picker' && (
            <button
              type="button"
              onClick={resetToPicker}
              className="btn-secondary"
              style={{ padding: '6px 10px', fontSize: '12px' }}
            >
              <ArrowLeft size={14} /> Cases
            </button>
          )}

          <ThemeToggle />
        </div>
      </div>
    </header>
  );
};
