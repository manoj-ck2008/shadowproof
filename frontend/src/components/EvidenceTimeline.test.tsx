import '@testing-library/jest-dom/vitest';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { EvidenceTimeline } from './EvidenceTimeline';
import { Evidence } from '../types';

describe('EvidenceTimeline', () => {
  it('displays local wall-clock timestamp verbatim for evidence items', () => {
    const items: Evidence[] = [
      {
        id: 'A1',
        case_id: 'demo_1',
        kind: 'photo',
        role: 'yard',
        filename: 'A1.jpg',
        sha256: 'abc123',
        exif: {
          taken_local: '2026-09-14T18:58:00+05:30',
          tz_assumed: false,
          lat: 13.0287,
          lon: 77.5199,
        },
      },
    ];

    render(<EvidenceTimeline caseId="demo_1" evidence={items} results={[]} />);
    expect(screen.getByText(/18:58 IST \(\+05:30\)/i)).toBeInTheDocument();
  });
});
