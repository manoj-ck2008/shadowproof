import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { FindingCard } from './FindingCard';
import { CheckResult } from '../types';

const SAMPLE_RESULT: CheckResult = {
  id: 'energy_balance',
  question: 'numbers',
  scope: 'case',
  evidence_ids: [],
  status: 'fail',
  title: 'Implied electricity intensity below operating minimum',
  summary: 'Implied electricity intensity falls below physical minimum.',
  derivation: [
    { kind: 'input', text: 'Monthly utility electricity: 1,200 kWh' },
    { kind: 'calc', text: 'Implied intensity: 3.0 kWh/t' },
  ],
  data: {
    monthly_electricity_kwh: 1200,
    claimed_monthly_t: 400,
    process_type: 'mechanical_shredding',
    specific_kwh_per_t: 3.0,
    bounds: { fail_below_kwh_per_t: 25, warn_below_kwh_per_t: 55, warn_above_kwh_per_t: 450 },
  },
  source: 'deterministic',
};

describe('FindingCard', () => {
  it('renders finding status, ledger bar, and toggles derivation trace', () => {
    render(
      <FindingCard
        result={SAMPLE_RESULT}
        caseId="demo_caseD"
        plantLat={13.0287}
        plantLon={77.5199}
      />
    );

    expect(screen.getByText('FAIL')).toBeInTheDocument();
    expect(screen.getByText(/Implied electricity intensity below operating minimum/i)).toBeInTheDocument();
    expect(screen.getByText(/floor 25 kWh\/t/i)).toBeInTheDocument();

    const toggleBtn = screen.getByRole('button', { name: /Hide trace/i });
    fireEvent.click(toggleBtn);
    expect(screen.queryByText(/Deterministic Derivation Log/i)).not.toBeInTheDocument();
  });
});
