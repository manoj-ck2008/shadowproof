import React from 'react';
import { CheckResult } from '../../types';

interface SlipEnergyLedgerProps {
  result: CheckResult;
}

export const SlipEnergyLedger: React.FC<SlipEnergyLedgerProps> = ({ result }) => {
  const d = result.data || {};

  if (result.id === 'slip_math') {
    const gross = d.gross_kg;
    const tare = d.tare_kg;
    const net = d.net_kg;
    const expected = gross != null && tare != null ? gross - tare : null;
    return (
      <div
        className="mt-3 grid grid-cols-2 gap-2 rounded-lg border p-3 font-mono text-xs sm:grid-cols-4"
        style={{
          backgroundColor: 'var(--bg-inset)',
          borderColor: 'var(--border-subtle)',
        }}
      >
        <div>
          <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Gross</div>
          <div className="font-semibold" style={{ color: 'var(--text-primary)' }}>
            {gross != null ? `${Number(gross).toLocaleString()} kg` : '--'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Tare</div>
          <div className="font-semibold" style={{ color: 'var(--text-primary)' }}>
            {tare != null ? `${Number(tare).toLocaleString()} kg` : '--'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Expected Net</div>
          <div className="font-semibold" style={{ color: 'var(--accent)' }}>
            {expected != null ? `${Number(expected).toLocaleString()} kg` : '--'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase" style={{ color: 'var(--text-muted)' }}>Printed Net</div>
          <div
            className="font-semibold"
            style={{ color: result.status === 'fail' ? 'var(--status-fail)' : 'var(--status-pass)' }}
          >
            {net != null ? `${Number(net).toLocaleString()} kg` : '--'}
          </div>
        </div>
      </div>
    );
  }

  if (result.id === 'energy_balance' && d.specific_kwh_per_t != null) {
    const eSpec = Number(d.specific_kwh_per_t);
    const bounds = d.bounds || {};
    const floor = Number(bounds.fail_below_kwh_per_t || 0);
    const warnLow = Number(bounds.warn_below_kwh_per_t || floor);
    const warnHigh = Number(bounds.warn_above_kwh_per_t || Math.max(warnLow * 4, 200));
    const pct = Math.max(2, Math.min(100, (eSpec / warnHigh) * 100));

    return (
      <div
        className="mt-3 rounded-lg border p-3 text-xs"
        style={{
          backgroundColor: 'var(--bg-inset)',
          borderColor: 'var(--border-subtle)',
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
          <span style={{ color: 'var(--text-muted)' }}>
            Process: {d.process_type} · {Number(d.monthly_electricity_kwh).toLocaleString()} kWh /{' '}
            {Number(d.claimed_monthly_t).toLocaleString()} t
          </span>
          <span
            className="font-bold"
            style={{
              color:
                result.status === 'fail'
                  ? 'var(--status-fail)'
                  : result.status === 'warn'
                  ? 'var(--status-warn)'
                  : 'var(--status-pass)',
            }}
          >
            {eSpec.toFixed(1)} kWh/t (floor {floor} kWh/t)
          </span>
        </div>
        <div
          className="mt-2 h-2.5 w-full overflow-hidden rounded-full"
          style={{ backgroundColor: 'var(--bg-card-subtle)' }}
        >
          <div
            className="h-full rounded-full transition-all"
            style={{
              width: `${pct}%`,
              backgroundColor:
                result.status === 'fail'
                  ? 'var(--status-fail)'
                  : result.status === 'warn'
                  ? 'var(--status-warn)'
                  : 'var(--status-pass)',
            }}
          />
        </div>
      </div>
    );
  }

  const capPct = d.percentage ?? d.utilization_pct;
  if (result.id === 'capacity' && capPct != null) {
    const pct = Math.max(0, Math.min(200, Number(capPct)));
    return (
      <div
        className="mt-3 rounded-lg border p-3 text-xs"
        style={{
          backgroundColor: 'var(--bg-inset)',
          borderColor: 'var(--border-subtle)',
        }}
      >
        <div className="flex items-center justify-between font-mono">
          <span style={{ color: 'var(--text-muted)' }}>
            Monthly Claimed vs Permitted Capacity
          </span>
          <span className="font-bold" style={{ color: 'var(--text-primary)' }}>
            {pct.toFixed(1)}%
          </span>
        </div>
        <div
          className="mt-2 h-2 w-full overflow-hidden rounded-full"
          style={{ backgroundColor: 'var(--bg-card-subtle)' }}
        >
          <div
            className="h-full rounded-full transition-all"
            style={{
              width: `${Math.min(100, pct)}%`,
              backgroundColor:
                result.status === 'fail'
                  ? 'var(--status-fail)'
                  : result.status === 'warn'
                  ? 'var(--status-warn)'
                  : 'var(--accent)',
            }}
          />
        </div>
      </div>
    );
  }

  return null;
};
