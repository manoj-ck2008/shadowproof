import { describe, expect, it } from 'vitest';
import { parseEvidenceWallClock, parseSlipWallClock } from './time';

describe('parseEvidenceWallClock (TZ wall-clock fidelity)', () => {
  it('preserves explicit IST wall-clock time verbatim regardless of browser timezone', () => {
    const parts = parseEvidenceWallClock('2026-09-14T18:58:12+05:30');
    expect(parts).not.toBeNull();
    expect(parts?.dateYMD).toBe('2026-09-14');
    expect(parts?.timeHHMM).toBe('18:58');
    expect(parts?.offsetStr).toBe('+05:30');
    expect(parts?.displayFull).toBe('18:58 IST (+05:30)');
  });

  it('uses fallback offset cleanly when ISO timestamp lacks explicit suffix', () => {
    const parts = parseEvidenceWallClock('2026-09-14T14:22:00', '+05:30');
    expect(parts?.timeHHMM).toBe('14:22');
    expect(parts?.offsetLabel).toBe('IST (+05:30)');
  });

  it('parses weighbridge slip date and HH:MM strings safely', () => {
    const parts = parseSlipWallClock('2026-09-15', '11:05', '+05:30');
    expect(parts?.dateYMD).toBe('2026-09-15');
    expect(parts?.displayFull).toBe('11:05 IST (+05:30)');
  });
});
