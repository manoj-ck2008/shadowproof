import React from 'react';
import {
  ArrowLeft,
  Camera,
  Compass,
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
    exitCapture,
    resetToPicker,
    setTourOpen,
  } = useAppStore();

  const activeProfile = config?.profiles?.find(
    (p) => p.profile_id === (activeCase?.profile_id || 'ewaste_cpcb_in')
  );

  const aiChip = () => {
    if (!health) {
      return (
        <span className="badge badge-info hidden sm:inline-flex" title="Checking system readiness">
          Checking
        </span>
      );
    }
    if (health.offline_mode || health.ai === 'offline') {
      return (
        <span className="badge badge-info hidden sm:inline-flex" title="Air-gapped deterministic + cached execution">
          <WifiOff size={11} /> Offline
        </span>
      );
    }
    if (health.ai === 'ready') {
      const label = health.provider && health.provider !== 'auto'
        ? `${health.provider} · ${health.model}`
        : health.model;
      return (
        <span className="badge badge-pass hidden md:inline-flex" title={`Active Observer: ${label}`}>
          {label}
        </span>
      );
    }
    return (
      <span className="badge badge-warn hidden sm:inline-flex" title="No cloud key; deterministic + heuristic cache active">
        Local Cache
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
      <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-2 px-3 sm:px-4">
        <div className="flex min-w-0 items-center gap-2.5">
          <button
            type="button"
            onClick={resetToPicker}
            className="flex shrink-0 items-center gap-2 text-left transition-opacity hover:opacity-85"
            aria-label="SHADOWPROOF home"
          >
            <div
              className="flex h-8 w-8 items-center justify-center rounded-lg border"
              style={{
                backgroundColor: 'var(--accent-solid)',
                borderColor: 'var(--accent)',
                color: '#FFFFFF',
              }}
            >
              <ShieldCheck size={17} />
            </div>
            <div className="leading-tight">
              <div className="flex items-center gap-1.5 whitespace-nowrap">
                <span className="text-sm font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                  SHADOWPROOF
                </span>
                <span className="hidden font-mono text-[10px] sm:inline" style={{ color: 'var(--text-dim)' }}>
                  v{config?.version || '2.0.0'}
                </span>
              </div>
              <div className="hidden text-[11px] xl:block" style={{ color: 'var(--text-muted)' }}>
                Don&apos;t trust the certificate. Check the shadow.
              </div>
            </div>
          </button>

          {activeCase && screen !== 'picker' && (
            <div
              className="hidden min-w-0 items-center gap-2 border-l pl-2.5 lg:flex"
              style={{ borderColor: 'var(--border-subtle)' }}
            >
              <span className="max-w-[180px] truncate text-xs font-medium" style={{ color: 'var(--text-primary)' }}>
                {activeCase.recycler}
              </span>
              <span className="badge badge-info shrink-0">
                {activeProfile?.display_name || activeCase.profile_id || 'CPCB E-Waste'}
              </span>
            </div>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5 whitespace-nowrap">
          {aiChip()}

          <button
            type="button"
            onClick={() => setTourOpen(true)}
            className="btn-secondary hidden md:inline-flex"
            style={{ padding: '6px 10px', fontSize: '12px' }}
          >
            <Compass size={13} /> Tour
          </button>

          <button
            type="button"
            onClick={() => (screen === 'capture' ? exitCapture() : setScreen('capture'))}
            className="btn-secondary"
            style={{ padding: '6px 10px', fontSize: '12px' }}
          >
            <Camera size={13} />
            <span className="hidden sm:inline">{screen === 'capture' ? 'Exit Capture' : 'Capture'}</span>
          </button>

          {screen !== 'picker' && screen !== 'capture' && (
            <button
              type="button"
              onClick={resetToPicker}
              className="btn-secondary"
              style={{ padding: '6px 10px', fontSize: '12px' }}
            >
              <ArrowLeft size={13} />
              <span className="hidden sm:inline">Cases</span>
            </button>
          )}

          <ThemeToggle />
        </div>
      </div>
    </header>
  );
};
